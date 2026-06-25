#!/usr/bin/env python3
"""
《XXX 上分日记》素材挖掘脚本

用法:
    python3 analyze.py <handle>

通过 Codeforces 公开 API 拉取某用户的全部 rated 比赛与提交记录，
计算出写"上分日记"所需的全部锐评素材，输出到 stdout。

不需要登录，不抓网页（CF 题面页有 Cloudflare 挑战，拿不到）。
题面和选手代码请人工粘贴：约定见 SKILL.md。
"""
import sys
import json
import ssl
import urllib.request
import collections
import datetime
import statistics

API = "https://codeforces.com/api"

# 部分环境(如自带证书过期的旧版 Python)会 CERTIFICATE_VERIFY_FAILED。
# CF API 是公开只读数据，这里放宽证书校验以保证脚本可跑。
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE


def fetch(path):
    req = urllib.request.Request(f"{API}/{path}", headers={"User-Agent": "cf-rating-diary"})
    with urllib.request.urlopen(req, timeout=30, context=_CTX) as r:
        d = json.load(r)
    if d.get("status") != "OK":
        raise SystemExit(f"API 失败: {d.get('comment')}")
    return d["result"]


def main(handle):
    info = fetch(f"user.info?handles={handle}")[0]
    rating = fetch(f"user.rating?handle={handle}")
    subs = fetch(f"user.status?handle={handle}&from=1&count=100000")

    print("=" * 60)
    print(f"选手: {info['handle']}  ({info.get('country','?')} {info.get('city','')})")
    print(f"组织: {info.get('organization','-')}")
    print(f"当前 rating: {info.get('rating','?')} ({info.get('rank','?')})  "
          f"峰值: {info.get('maxRating','?')} ({info.get('maxRank','?')})")
    reg = datetime.datetime.utcfromtimestamp(info['registrationTimeSeconds']).strftime('%Y-%m-%d')
    print(f"注册于: {reg}")
    print("=" * 60)

    rating_history(rating)
    verdict_stats(subs)
    signin_stats(subs)
    most_resubmitted(subs)
    per_contest(subs)
    gaps(rating)
    timelines_hint(subs)


def rating_history(rating):
    print(f"\n### 上分史 (共 {len(rating)} 场 rated)\n")
    for r in rating:
        t = datetime.datetime.utcfromtimestamp(r['ratingUpdateTimeSeconds']).strftime('%Y-%m-%d')
        d = r['newRating'] - r['oldRating']
        sign = '+' if d >= 0 else ''
        print(f"{t} | cid={r['contestId']:<5} rank={r['rank']:>6} | "
              f"{r['oldRating']:>4}->{r['newRating']:>4} ({sign}{d:>4}) | {r['contestName'][:50]}")
    # 关键节点
    deltas = [(r['newRating'] - r['oldRating'], r) for r in rating]
    worst = min(deltas, key=lambda x: x[0])
    best = max(deltas, key=lambda x: x[0])
    peak = max(rating, key=lambda x: x['newRating'])
    print(f"\n  单场最大涨幅: +{best[0]} @ cid={best[1]['contestId']} {best[1]['contestName'][:40]}")
    print(f"  单场最大跌幅: {worst[0]} @ cid={worst[1]['contestId']} {worst[1]['contestName'][:40]}")
    print(f"  历史峰值: {peak['newRating']} @ cid={peak['contestId']} {peak['contestName'][:40]}")


def verdict_stats(subs):
    print("\n### 提交结果分布\n")
    v = collections.Counter(s.get('verdict', '?') for s in subs)
    total = len(subs)
    for k, c in v.most_common():
        print(f"  {k:<25} {c:>5}  ({c*100/total:.1f}%)")
    ac = v.get('OK', 0)
    wa = v.get('WRONG_ANSWER', 0)
    print(f"\n  总提交 {total}, AC {ac}, WA {wa}, AC率 {ac*100/total:.1f}%")
    if wa > ac:
        print("  >>> 看点: WA 比 AC 还多 <<<")


def signin_stats(subs):
    print("\n### 签到题 (A/B) 首发命中率\n")
    for idx_target in ('A', 'B'):
        byc = collections.defaultdict(list)
        for s in subs:
            if s.get('author', {}).get('participantType') != 'CONTESTANT':
                continue
            if s['problem'].get('index') != idx_target:
                continue
            byc[s['contestId']].append(s)
        if not byc:
            continue
        total = len(byc)
        first_ac = 0
        never = []
        for cid, ss in byc.items():
            ss.sort(key=lambda x: x.get('relativeTimeSeconds', 0))
            if ss[0]['verdict'] == 'OK':
                first_ac += 1
            if not any(x['verdict'] == 'OK' for x in ss):
                never.append(cid)
        print(f"  {idx_target} 题: 共 {total} 场, 首发 AC {first_ac} 场 ({first_ac*100//total}%)"
              + (f", 打到最后没过: {never}" if never else ""))


def most_resubmitted(subs):
    print("\n### 单题反复提交 TOP 20 (比赛中)\n")
    groups = collections.defaultdict(list)
    for s in subs:
        if s.get('author', {}).get('participantType') != 'CONTESTANT':
            continue
        p = s['problem']
        key = (s['contestId'], p.get('index'), p.get('name'), p.get('rating', ''))
        groups[key].append(s)
    rows = []
    for key, ss in groups.items():
        cid, idx, name, rating = key
        got = any(x['verdict'] == 'OK' for x in ss)
        verdicts = [x['verdict'] for x in ss]
        rows.append((len(ss), cid, idx, name, rating, got, verdicts))
    rows.sort(reverse=True)
    for ntry, cid, idx, name, rating, got, verdicts in rows[:20]:
        vc = collections.Counter(verdicts)
        vcs = ' '.join(f"{k.split('_')[0]}x{v}" for k, v in vc.most_common())
        flag = 'AC' if got else '!!没过!!'
        print(f"  cid={cid} {idx} [*{rating}] try={ntry:>2} {flag:<8} | {vcs} | {name[:28]}")


def per_contest(subs):
    print("\n### 每场解题/提交概览\n")
    byc = collections.defaultdict(lambda: {'subs': 0, 'solved': set()})
    for s in subs:
        if s.get('author', {}).get('participantType') != 'CONTESTANT':
            continue
        byc[s['contestId']]['subs'] += 1
        if s['verdict'] == 'OK':
            byc[s['contestId']]['solved'].add(s['problem'].get('index'))
    if not byc:
        return
    solved = [len(v['solved']) for v in byc.values()]
    print(f"  平均每场解题: {sum(solved)/len(solved):.2f}, 中位数 {statistics.median(solved)}")
    print(f"  平均每场提交: {sum(v['subs'] for v in byc.values())/len(byc):.2f}")
    print(f"  解最多一场: {max(solved)} 题")
    print(f"  只解出 1 题: {sum(1 for x in solved if x == 1)} 场")
    print(f"  爆零(0题): {sum(1 for x in solved if x == 0)} 场")
    zeros = [cid for cid, v in byc.items() if len(v['solved']) == 0]
    if zeros:
        print(f"  爆零场次 cid: {zeros}")


def gaps(rating):
    print("\n### 比赛间隔 (找'消失'的时段)\n")
    big = []
    for a, b in zip(rating, rating[1:]):
        d = (b['ratingUpdateTimeSeconds'] - a['ratingUpdateTimeSeconds']) / 86400
        if d >= 90:
            ta = datetime.datetime.utcfromtimestamp(a['ratingUpdateTimeSeconds']).strftime('%Y-%m-%d')
            tb = datetime.datetime.utcfromtimestamp(b['ratingUpdateTimeSeconds']).strftime('%Y-%m-%d')
            big.append((d, ta, tb, a['newRating'], b['newRating']))
    if not big:
        print("  没有超过 90 天的空档")
    for d, ta, tb, r1, r2 in big:
        delta = r2 - r1
        print(f"  {ta} -> {tb}  消失 {d:.0f} 天, 回归后 {r1}->{r2} ({'+' if delta>=0 else ''}{delta})")


def timelines_hint(subs):
    """对'反复提交没过'或'反复提交才过'的题，打印开赛相对时间线，重建临场心理。"""
    print("\n### 候选名场面的提交时间线 (供撰写时引用)\n")
    groups = collections.defaultdict(list)
    for s in subs:
        if s.get('author', {}).get('participantType') != 'CONTESTANT':
            continue
        groups[(s['contestId'], s['problem'].get('index'))].append(s)
    # 选出 try>=5 的题
    cands = [(k, v) for k, v in groups.items() if len(v) >= 5]
    cands.sort(key=lambda x: -len(x[1]))
    for (cid, idx), ss in cands[:6]:
        ss.sort(key=lambda x: x.get('relativeTimeSeconds', 0))
        rating = ss[0]['problem'].get('rating', '')
        name = ss[0]['problem'].get('name', '')
        got = any(x['verdict'] == 'OK' for x in ss)
        print(f"  --- cid={cid} {idx} [*{rating}] {'AC' if got else '没过'} | {name[:30]} ---")
        for s in ss:
            rel = s.get('relativeTimeSeconds', 0) / 60
            print(f"      t={rel:6.1f}min  {s['verdict']:<22} passed={s.get('passedTestCount','?')}  subId={s['id']}")


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit("用法: python3 analyze.py <handle>")
    main(sys.argv[1])
