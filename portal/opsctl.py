#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
opsctl — 服务器「项目映射开关 / 维修中开关 / 定时操作」统一管理

【立即操作】
  python3 /root/ops/opsctl.py status                 总览
  python3 /root/ops/opsctl.py site list              查看所有项目映射（8082 / 8081 / 80上的/trip/）
  python3 /root/ops/opsctl.py site on trip-8082      开启 8082 映射（也可写 8082 / trip）
  python3 /root/ops/opsctl.py site off trip-8082     关闭 8082 映射
  python3 /root/ops/opsctl.py site on sql-8081       开启 8081 映射（也可写 8081 / sql）
  python3 /root/ops/opsctl.py site off sql-8081      关闭 8081 映射
  python3 /root/ops/opsctl.py maintenance on         默认端口登录页 → 维修中
  python3 /root/ops/opsctl.py maintenance off        恢复登录/注册

【定时操作】按时间点自动执行上面的动作（服务器 cron 每分钟调用 run）
  python3 /root/ops/opsctl.py sched list                                   查看全部定时操作
  python3 /root/ops/opsctl.py sched add 08:00 site:trip-8082:on --days daily
  python3 /root/ops/opsctl.py sched add 22:00 site:trip-8082:off --days daily
  python3 /root/ops/opsctl.py sched add 09:00 site:sql-8081:on --days workday --name "工作日开放SQL"
  python3 /root/ops/opsctl.py sched add 23:30 maintenance:on --days daily
  python3 /root/ops/opsctl.py sched del o1 / enable o1 / disable o1
  python3 /root/ops/opsctl.py sched test o1           立刻按这条操作执行一次
  python3 /root/ops/opsctl.py run                     定时执行入口（cron 每分钟调用，不需要手动跑）

动作格式：
  site:<映射名>:on|off|toggle     如 site:trip-8082:on、site:sql-8081:off、site:trip-80:toggle
  maintenance:on|off|toggle

--days 支持：daily（每天）、workday（周一至周五）、weekend（周六日）、mon,wed,fri（指定星期）
"""
import argparse
import datetime
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

OPS_DIR = '/root/ops'
SCHED_FILE = os.path.join(OPS_DIR, 'schedule.json')
LOG_FILE = '/var/log/opsctl.log'
MAINT_FILE = '/var/www/portal/maintenance.json'

NGINX = shutil.which('nginx') or '/usr/sbin/nginx'
SYSTEMCTL = shutil.which('systemctl') or '/usr/bin/systemctl'

# 可开/关的「项目映射」：都是「配置模板 + 启用软链」，开关 = 增减软链 + reload nginx
SITES = {
    'trip-8082': {
        'desc': '旅行规划（8082 端口独立入口）',
        'target': '/etc/nginx/sites-available/trip-8082',
        'link': '/etc/nginx/sites-enabled/trip-8082',
    },
    'sql-8081': {
        'desc': 'SQL 项目 NL2SQL（8081 端口独立入口）',
        'target': '/etc/nginx/sites-available/sql-8081',
        'link': '/etc/nginx/sites-enabled/sql-8081',
    },
    'trip-80': {
        'desc': '80 端口下的 /trip/ 与 /trip/api/ 路径映射',
        'target': '/etc/nginx/snippets/trip-80.conf',
        'link': '/etc/nginx/snippets/trip-80-enabled/trip-80.conf',
    },
}

SITE_ALIASES = {
    '8082': 'trip-8082', 'trip': 'trip-8082', 'travel': 'trip-8082', '旅行': 'trip-8082',
    '8081': 'sql-8081', 'sql': 'sql-8081', 'nl2sql': 'sql-8081', '数据库': 'sql-8081',
}

DAY_LABELS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
DAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']


# ---------------- 基础 ----------------
def log(msg):
    line = '[%s] %s' % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), msg)
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except OSError:
        pass
    return line


def run_cmd(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = (p.stdout or '') + (p.stderr or '')
    return p.returncode, out.strip()


def nginx_reload():
    code, out = run_cmd([NGINX, '-t'])
    if code != 0:
        return False, 'nginx -t 失败: ' + (out or 'unknown')
    code, out = run_cmd([SYSTEMCTL, 'reload', 'nginx'])
    if code != 0:
        return False, 'reload nginx 失败: ' + (out or 'unknown')
    return True, 'ok'


def _port_open(port):
    """本机端口是否有进程在监听（nginx 映射开关的生效校验）"""
    try:
        s = socket.create_connection(('127.0.0.1', port), timeout=0.4)
        s.close()
        return True
    except OSError:
        return False


def _http_status(url):
    try:
        req = urllib.request.Request(url, method='GET')
        with urllib.request.urlopen(req, timeout=1.5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0


def verify_site(key, state, timeout=6.0):
    """等待 nginx reload 真正生效（reload 是异步的）：端口/路径响应与期望一致"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if key == 'trip-8082':
            ok = _port_open(8082) == state
        elif key == 'sql-8081':
            ok = _port_open(8081) == state
        elif key == 'trip-80':
            st = _http_status('http://127.0.0.1/trip/')
            ok = (st == 200) if state else (st in (404, 403))
        else:
            ok = True
        if ok:
            return True
        time.sleep(0.15)
    return False


def resolve_site(name):
    n = (name or '').strip().lower()
    n = SITE_ALIASES.get(n, n)
    if n not in SITES:
        raise ValueError('未知映射: %s（可用: %s，或直接写端口号 8082 / 8081）' % (name, ', '.join(SITES)))
    return n


# ---------------- 项目映射 ----------------
def site_state(key):
    return os.path.lexists(SITES[key]['link'])


def set_site(key, state):
    cfg = SITES[key]
    target, link = cfg['target'], cfg['link']
    if state and not os.path.exists(target):
        raise RuntimeError('缺少映射配置模板: %s' % target)
    os.makedirs(os.path.dirname(link), exist_ok=True)
    before = os.path.lexists(link)
    old = os.readlink(link) if (before and os.path.islink(link)) else target

    def rollback():
        if before:
            if not os.path.lexists(link):
                os.symlink(old, link)
        else:
            if os.path.lexists(link):
                os.unlink(link)

    if state:
        if not before:
            os.symlink(target, link)
    else:
        if before:
            os.unlink(link)

    ok, msg = nginx_reload()
    if not ok:
        rollback()
        nginx_reload()
        raise RuntimeError('映射切换失败，已回滚: ' + msg)
    # nginx reload 是异步的，等实际生效后再返回，保证紧接着的访问/下一个定时操作看到的是新状态
    if not verify_site(key, state):
        raise RuntimeError('已改配置并 reload，但 6 秒内未检测到生效，请检查 %s -t 与 nginx 状态' % NGINX)


# ---------------- 维修中 ----------------
def get_maintenance():
    try:
        with open(MAINT_FILE, encoding='utf-8') as f:
            return bool(json.load(f).get('maintenance'))
    except Exception:
        return False


def set_maintenance(state):
    data = {
        'maintenance': bool(state),
        'updated_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
    }
    os.makedirs(os.path.dirname(MAINT_FILE), exist_ok=True)
    tmp = MAINT_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.chmod(tmp, 0o644)
    os.replace(tmp, MAINT_FILE)


# ---------------- 定时操作 ----------------
def load_sched():
    if not os.path.exists(SCHED_FILE):
        return []
    try:
        with open(SCHED_FILE, encoding='utf-8') as f:
            d = json.load(f)
        return d.get('items', []) if isinstance(d, dict) else list(d)
    except Exception:
        return []


def save_sched(items):
    os.makedirs(OPS_DIR, exist_ok=True)
    tmp = SCHED_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'items': items}, f, ensure_ascii=False, indent=2)
    os.replace(tmp, SCHED_FILE)


def parse_days(s):
    s = (s or 'daily').strip().lower()
    if s in ('daily', 'everyday', 'every', 'all', '每天', '每日', '*'):
        return list(range(7))
    if s in ('workday', 'weekday', 'workdays', 'weekdays', '工作日'):
        return [0, 1, 2, 3, 4]
    if s in ('weekend', 'weekends', '周末'):
        return [5, 6]
    out = []
    for tok in s.replace('，', ',').split(','):
        tok = tok.strip()
        if not tok:
            continue
        if tok in DAY_KEYS:
            out.append(DAY_KEYS.index(tok))
        elif tok.isdigit() and 1 <= int(tok) <= 7:
            out.append(int(tok) - 1)
        else:
            raise ValueError('无法识别的星期: %s（可用 daily / workday / weekend / mon,fri）' % tok)
    return sorted(set(out))


def days_text(days):
    days = sorted(days)
    if days == list(range(7)):
        return '每天'
    if days == [0, 1, 2, 3, 4]:
        return '工作日'
    if days == [5, 6]:
        return '周末'
    return ','.join(DAY_LABELS[d] for d in days)


def normalize_action(action):
    """校验动作并返回规范化后的动作（映射别名 → 标准名）"""
    parts = (action or '').strip().split(':')
    if len(parts) == 3 and parts[0].lower() == 'site':
        key = resolve_site(parts[1])
        op = parts[2].lower()
        if op not in ('on', 'off', 'toggle'):
            raise ValueError('映射动作只能是 on / off / toggle')
        return 'site:%s:%s' % (key, op)
    if len(parts) == 2 and parts[0].lower() == 'maintenance':
        op = parts[1].lower()
        if op not in ('on', 'off', 'toggle'):
            raise ValueError('维修中动作只能是 on / off / toggle')
        return 'maintenance:' + op
    raise ValueError('动作格式不对: %s（示例 site:trip-8082:on、site:sql-8081:off、maintenance:on）' % action)


def execute_action(action):
    parts = normalize_action(action).split(':')
    if parts[0] == 'site':
        key, op = parts[1], parts[2]
        cur = site_state(key)
        new = True if op == 'on' else False if op == 'off' else (not cur)
        if new == cur:
            return '%s 已是 %s，无需变更' % (key, '开启' if cur else '关闭')
        set_site(key, new)
        return '%s -> %s' % (key, '开启（已暴露）' if new else '关闭（已隐藏）')
    # maintenance
    op = parts[1]
    cur = get_maintenance()
    new = True if op == 'on' else False if op == 'off' else (not cur)
    if new == cur:
        return '维修中 已是 %s，无需变更' % ('开启' if cur else '关闭')
    set_maintenance(new)
    return '维修中 -> %s' % ('开启' if new else '关闭')


def next_item_id(items):
    n = 0
    for it in items:
        m = re.match(r'^o(\d+)$', str(it.get('id', '')))
        if m:
            n = max(n, int(m.group(1)))
    return 'o%d' % (n + 1)


# ---------------- 命令实现 ----------------
def print_sites():
    for key in SITES:
        print('  %-10s [%s]  %s' % (key, '开启' if site_state(key) else '关闭', SITES[key]['desc']))


def cmd_status(args):
    print('【项目映射】')
    print_sites()
    print('【维修中（默认端口 80 登录页）】')
    print('  当前：%s' % ('开启（登录/注册框显示维修中）' if get_maintenance() else '关闭（正常登录/注册）'))
    print('【定时操作】')
    items = load_sched()
    if not items:
        print('  （暂无）')
        return
    for it in items:
        print('  %-4s %s %-5s %-24s %s  %s  最近: %s %s' % (
            it['id'], it['time'], days_text(it.get('days', list(range(7)))), it['action'],
            '启用' if it.get('enabled', True) else '停用', it.get('name', ''),
            it.get('last_run') or '-', it.get('last_result', '')
        ))


def cmd_site(args):
    if args.op == 'list':
        print_sites()
        return
    try:
        key = resolve_site(args.name)
        res = execute_action('site:%s:%s' % (key, args.op))
        print(log('site:%s:%s -> %s' % (key, args.op, res)))
        print_sites()
    except Exception as e:
        print('失败:', e, file=sys.stderr)
        log('site:%s:%s error: %s' % (args.name, args.op, e))
        sys.exit(1)


def cmd_maintenance(args):
    if args.op == 'status':
        print('维修中：%s' % ('开启' if get_maintenance() else '关闭'))
        return
    try:
        res = execute_action('maintenance:' + args.op)
        print(log('maintenance:%s -> %s' % (args.op, res)))
    except Exception as e:
        print('失败:', e, file=sys.stderr)
        log('maintenance:%s error: %s' % (args.op, e))
        sys.exit(1)


def cmd_sched(args):
    items = load_sched()
    if args.op == 'list':
        if not items:
            print('（暂无定时操作）')
            return
        for it in items:
            print('  %-4s %s %-5s %-24s %s  %s  last=%s %s' % (
                it['id'], it['time'], days_text(it.get('days', list(range(7)))), it['action'],
                '启用' if it.get('enabled', True) else '停用', it.get('name', ''),
                it.get('last_run') or '-', it.get('last_result', '')))
        return
    if args.op == 'add':
        if not re.match(r'^([01]\d|2[0-3]):[0-5]\d$', args.time or ''):
            print('时间格式应为 HH:MM（24小时制），如 08:00', file=sys.stderr)
            sys.exit(1)
        try:
            action = normalize_action(args.action)
            days = parse_days(args.days)
        except ValueError as e:
            print('参数错误:', e, file=sys.stderr)
            sys.exit(1)
        oid = next_item_id(items)
        items.append({
            'id': oid, 'time': args.time, 'days': days, 'action': action,
            'name': args.name or '', 'enabled': True, 'last_run': '', 'last_result': '',
        })
        save_sched(items)
        msg = '已添加定时操作 %s：%s %s %s %s' % (oid, args.time, days_text(days), action, args.name or '')
        print(msg)
        log('sched add ' + msg)
        return
    if args.op in ('del', 'enable', 'disable', 'test'):
        ids = [x for x in [args.time, args.action] if x] + list(getattr(args, 'item_id', None) or [])
        for oid in ids:
            it = next((x for x in items if x['id'] == oid), None)
            if not it:
                print('找不到定时操作: %s' % oid, file=sys.stderr)
                sys.exit(1)
            if args.op == 'del':
                items = [x for x in items if x['id'] != oid]
                save_sched(items)
                print('已删除定时操作 %s' % oid)
                log('sched del %s' % oid)
            elif args.op == 'enable':
                it['enabled'] = True
                save_sched(items)
                print('已启用 %s' % oid)
            elif args.op == 'disable':
                it['enabled'] = False
                save_sched(items)
                print('已停用 %s' % oid)
            elif args.op == 'test':
                try:
                    res = execute_action(it['action'])
                    print('%s：%s -> %s' % (oid, it['action'], res))
                    log('[SCHED-TEST] %s %s -> %s' % (oid, it['action'], res))
                except Exception as e:
                    print('%s 执行失败: %s' % (oid, e), file=sys.stderr)
                    log('[SCHED-TEST-ERROR] %s %s -> %s' % (oid, it['action'], e))


def cmd_run(args):
    # 防止并发重入
    lock_f = None
    try:
        os.makedirs(OPS_DIR, exist_ok=True)
        lock_f = open(os.path.join(OPS_DIR, '.run.lock'), 'w')
        try:
            import fcntl
            fcntl.flock(lock_f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except ImportError:
            pass
    except OSError:
        pass

    now = datetime.datetime.now()
    if args.at:
        if not re.match(r'^([01]\d|2[0-3]):[0-5]\d$', args.at):
            print('--at 需要 HH:MM 格式', file=sys.stderr)
            sys.exit(1)
        hh, mm = [int(x) for x in args.at.split(':')]
        now = now.replace(hour=hh, minute=mm)
    today = now.strftime('%Y-%m-%d')
    hhmm = now.strftime('%H:%M')
    wd = now.weekday()

    items = load_sched()
    changed = False
    for it in items:
        if not it.get('enabled', True):
            continue
        if it.get('time') != hhmm:
            continue
        if wd not in it.get('days', list(range(7))):
            continue
        if it.get('last_run') == today and not args.ignore_last:
            continue
        try:
            res = execute_action(it['action'])
            log('[SCHED] %s %s | %s -> %s' % (it['id'], it.get('name', ''), it['action'], res))
            it['last_result'] = res
        except Exception as e:
            log('[SCHED-ERROR] %s %s | %s -> %s' % (it['id'], it.get('name', ''), it['action'], e))
            it['last_result'] = 'ERROR: ' + str(e)
        it['last_run'] = today
        it['last_run_at'] = now.isoformat(timespec='seconds')
        changed = True
    if changed:
        save_sched(items)
    if lock_f:
        lock_f.close()


def main():
    parser = argparse.ArgumentParser(
        description='opsctl — 项目映射 / 维修中 / 定时操作 管理',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('status', help='总览')
    p.set_defaults(func=cmd_status)

    p = sub.add_parser('site', help='项目映射开关（8082 旅行规划 / 8081 SQL项目 / 80上的/trip/）')
    p.add_argument('op', choices=['list', 'on', 'off'])
    p.add_argument('name', nargs='?', default='')
    p.set_defaults(func=cmd_site)

    p = sub.add_parser('maintenance', help='默认端口登录页维修中开关')
    p.add_argument('op', choices=['on', 'off', 'status'])
    p.set_defaults(func=cmd_maintenance)

    p = sub.add_parser('sched', help='定时操作（按时间点自动执行动作）')
    p.add_argument('op', choices=['list', 'add', 'del', 'enable', 'disable', 'test'])
    p.add_argument('time', nargs='?', default=None)
    p.add_argument('action', nargs='?', default=None)
    p.add_argument('item_id', nargs='*')
    p.add_argument('--days', default='daily', help='daily / workday / weekend / mon,wed,fri')
    p.add_argument('--name', default='', help='备注')
    p.set_defaults(func=cmd_sched)

    p = sub.add_parser('run', help='定时执行入口（cron 每分钟调用）')
    p.add_argument('--at', default=None, help='调试：模拟 HH:MM')
    p.add_argument('--ignore-last', action='store_true', help='调试：忽略今日已执行')
    p.set_defaults(func=cmd_run)

    args = parser.parse_args()
    if args.cmd == 'site' and args.op != 'list' and not args.name:
        parser.error('需要指定映射名，如: site on 8082 或 site on sql-8081')
    if args.cmd == 'sched' and args.op == 'add' and (not args.time or not args.action):
        parser.error('用法: sched add HH:MM 动作 [--days daily] [--name 备注]')
    if args.cmd == 'sched' and args.op in ('del', 'enable', 'disable', 'test'):
        ids = [x for x in [args.time, args.action] if x] + list(args.item_id or [])
        if not ids:
            parser.error('需要指定编号，如: sched del o1')
    args.func(args)


if __name__ == '__main__':
    main()
