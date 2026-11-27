#!/bin/sh
'''command' -v python3 >/dev/null 2>&1 || exit 0; exec python3 "$0" "$@" 2>/dev/null
' '''
"""Capture and replay offline Telar writes. JSON input is read from stdin."""
import fcntl
import http.client
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import uuid
from datetime import datetime, timezone
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

TOOLS = {'save_memory', 'save_memories', 'save_checkpoint', 'finish_checkpoint', 'save_decision', 'activity'}
LIMIT = 256 * 1024
AGE = 7 * 86400
DATA = Path(os.environ.get('CLAUDE_PLUGIN_DATA') or os.path.join(os.environ.get('TMPDIR', '/tmp'), 'telar-plugin-' + str(os.getuid())))
URL = (os.environ.get('CLAUDE_PLUGIN_OPTION_TELAR_URL') or os.environ.get('TELAR_URL') or '').rstrip('/')
TOKEN = os.environ.get('CLAUDE_PLUGIN_OPTION_TELAR_TOKEN') or os.environ.get('TELAR_MCP_TOKEN') or ''

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

OPENER = urllib.request.build_opener(NoRedirect())

def safe_url(url):
    parsed = urllib.parse.urlsplit(url)
    return parsed.scheme in ('http', 'https') and bool(parsed.hostname) and not (parsed.username or parsed.password or parsed.query or parsed.fragment)

def request(path, body=None, timeout=2):
    headers = {'Authorization': 'Bearer ' + TOKEN, 'Accept': 'application/json, text/event-stream'}
    if body is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(URL + path, data=body, headers=headers)
    try:
        with OPENER.open(req, timeout=timeout) as response:
            return response.status, response.read(1024 * 1024).decode('utf-8', 'replace')
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, exc.read(1024 * 1024).decode('utf-8', 'replace')
        except (OSError, ValueError, http.client.HTTPException):
            return exc.code, ''
    except (OSError, ValueError, http.client.HTTPException):
        return 0, ''

def secure_data(create=False):
    if create:
        DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = DATA.lstat()
    if not DATA.is_dir() or os.path.islink(DATA) or info.st_uid != os.getuid():
        raise ValueError('unsafe data directory')
    if info.st_mode & 0o077:
        DATA.chmod(0o700)

def open_file(name, flags, mode=0o600):
    fd = os.open(DATA / name, flags | os.O_NOFOLLOW, mode)
    info = os.fstat(fd)
    if info.st_uid != os.getuid() or info.st_mode & 0o022:
        os.close(fd)
        raise ValueError('unsafe data file')
    return fd

def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(key)
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)

PERMANENT = {'sensitive_content', 'memory_forgotten', 'memory_paused', 'memory_disabled_for_project', 'replace_target_missing', 'validation_error', 'invalid_content', 'invalid_activity', 'invalid_arguments', 'missing_arguments', 'not_found', 'possible_duplicate'}

def settled(status, body, tool):
    return outcome(status, body, tool)[0] == 'drop'

def outcome(status, body, tool):
    if status == 204 and tool == 'activity':
        return 'drop', None
    if status in (0, 401, 408, 429) or 300 <= status < 400 or status >= 500:
        return 'stop', None
    try:
        if status != 200:
            # The app wraps errors as {"error": {...}}; {"detail": {...}} is the unwrapped form.
            parsed = json.loads(body)
            detail = parsed.get('error') or parsed.get('detail', {})
            code = detail.get('code')
            if not isinstance(code, str):
                return 'stop', None
            message = detail.get('message', '').lower()
            if code in ('read_only_mode', 'read_only', 'unauthenticated', 'authentication_failed') or (code == 'unauthorized' and 'scope' not in message and 'required access' not in message):
                return 'stop', None
            return ('drop' if code in PERMANENT else 'keep'), None
        if body.lstrip().startswith('data:'):
            body = next(line[5:].strip() for line in body.splitlines() if line.startswith('data:'))
        response = json.loads(body)
        if isinstance(response.get('error'), dict) and response['error'].get('code') in (-32602, -32601):
            return 'drop', None
        result = response['result']
        # Argument validation errors carry text only: that item's problem, not the server's.
        if result.get('isError') is True and 'structuredContent' not in result:
            return 'keep', None
        content = result['structuredContent']
        if not isinstance(content, dict) or not isinstance(result.get('isError'), bool):
            return 'stop', None
        if result['isError']:
            error = content.get('error', {})
            code = error.get('code')
            if not isinstance(code, str):
                return 'stop', None
            if code in ('read_only_mode', 'read_only', 'capability_unavailable', 'unauthenticated', 'authentication_failed') or (code == 'unauthorized' and 'scope' not in error.get('message', '').lower() and 'access this tool' not in error.get('message', '').lower()):
                return 'stop', None
            return ('drop' if code in PERMANENT and error.get('retryable') is not True else 'keep'), None
        state, code = content.get('status'), content.get('code')
        if state == 'conflict' or code == 'revision_conflict':
            return 'keep', None
        if state in ('possible_duplicate',) or code in PERMANENT:
            return 'drop', None
        if state in ('rejected', 'error'):
            return 'keep', None
        if tool in ('save_memory', 'save_memories') and state not in ('saved', 'updated'):
            return 'stop', None
        if tool in ('save_checkpoint', 'finish_checkpoint') and not isinstance(content.get('revision'), int):
            return 'stop', None
        return 'drop', content.get('revision')
    except (ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return 'stop', None

def secret(value):
    # Fail closed if the generated detector is missing or invalid.
    spec = json.loads((Path(__file__).parent / 'secret-patterns.json').read_text())
    value = ''.join(c for c in unicodedata.normalize('NFKC', value) if unicodedata.category(c) != 'Cf')
    for entry in spec['patterns']:
        if re.search(entry['pattern'], value, re.I if entry.get('ignore_case') else 0):
            return True
    entropy = spec['high_entropy']
    for match in re.finditer(entropy['pattern'], value):
        candidate = match.group()
        if re.fullmatch(entropy['exclude_identifier'], candidate) or re.search(entropy['exclude_after'], value[max(0, match.start()-80):match.start()]):
            continue
        counts = Counter(candidate)
        bits = -sum((n / len(candidate)) * math.log2(n / len(candidate)) for n in counts.values())
        if bits >= entropy['minimum_entropy'] and not re.fullmatch(r'[0-9a-fA-F]+', candidate) and any(c.isdigit() for c in candidate) and any(c.islower() for c in candidate) and any(c.isupper() for c in candidate):
            return True
    return False

def disabled(cwd, sid):
    if not sid or not re.fullmatch(r'[A-Za-z0-9_-]+', sid) or (DATA / 'incognito' / sid).exists():
        return True
    try:
        root = subprocess.run(['git', '-C', cwd, 'rev-parse', '--show-toplevel'], capture_output=True, text=True, timeout=1).stdout.strip() or cwd
        config = Path(root) / '.telar' / 'project.json'
        return config.exists() and json.loads(config.read_text()).get('memory') == 'off'
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return None

def delegated_child():
    """True only for a delegated T3 child thread. Copies shipped without t3-thread are never one."""
    helper = Path(__file__).with_name('t3-thread')
    if not helper.is_file():
        return False
    try:
        done = subprocess.run(['sh', str(helper), 'child'], capture_output=True, text=True, timeout=1.5)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.stdout.strip() == 'true'

def rewrite(items):
    lines = [json.dumps(item, ensure_ascii=False, separators=(',', ':')) + '\n' for item in items]
    while len(lines) > 200 or sum(len(line.encode()) for line in lines) > LIMIT:
        lines.pop(0)
    fd, name = tempfile.mkstemp(prefix='.outbox-', dir=DATA)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as output:
            output.writelines(lines)
        os.replace(name, DATA / 'outbox.jsonl')
    finally:
        if os.path.exists(name):
            os.unlink(name)

def load():
    try:
        with os.fdopen(open_file('outbox.jsonl', os.O_RDONLY), 'rb') as source:
            items = []
            for line in source:
                try:
                    items.append(json.loads(line.decode('utf-8')))
                except (ValueError, UnicodeDecodeError):
                    continue
        return [item for item in items if isinstance(item, dict) and isinstance(item.get('time'), (int, float)) and item['time'] > time.time() - AGE]
    except FileNotFoundError:
        return []

def same_checkpoint(first, second):
    """Two drafts of one checkpoint from one session, based on the same revision (or both on none)."""
    keys = ('project', 'title', 'expected_revision')
    return first.get('tool') == second.get('tool') == 'save_checkpoint' and first.get('session_id') == second.get('session_id') and all(first.get('arguments', {}).get(k) == second.get('arguments', {}).get(k) for k in keys)

def add(item):
    tool, args = item.get('tool'), item.get('arguments')
    if not item.get('session_id'):
        return 'missing session_id'
    if tool not in TOOLS or not isinstance(args, dict):
        return 'invalid tool or arguments'
    if not safe_url(URL):
        return 'missing or invalid Telar URL'
    state = disabled(item.get('cwd') or os.getcwd(), item.get('session_id') or '')
    if state is not False:
        return 'incognito or memory disabled' if state else 'invalid project configuration'
    if tool == 'activity' and not args.get('thread'):
        return 'missing activity thread'
    if tool in ('save_memory', 'save_memories'):
        args.setdefault('origin', 't3' if os.environ.get('CLAUDE_CODE_ENTRYPOINT') == 't3-code' else 'cli')
    # Splitting batches ensures each result is independently acknowledged.
    if tool == 'save_memories':
        results = [add({'tool': 'save_memory', 'arguments': dict(fact, origin=args['origin'], project=args.get('project')), 'cwd': item.get('cwd'), 'session_id': item.get('session_id')}) for fact in args.get('items', [])]
        return next((result for result in results if result), None) if results else 'empty batch'
    entry = {'id': uuid.uuid4().hex, 'time': time.time(), 'url': URL, 'tool': tool, 'arguments': args, 'cwd': item.get('cwd') or os.getcwd(), 'session_id': item.get('session_id')}
    serialized = json.dumps(entry, ensure_ascii=False)
    if len(serialized.encode()) + 1 > LIMIT or TOKEN and TOKEN in serialized or secret('\n'.join(strings(args))):
        return 'content too large or contains a secret'
    secure_data(create=True)
    with os.fdopen(open_file('outbox.lock', os.O_CREAT | os.O_RDWR), 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        items = load()
        if tool == 'activity':
            items = [old for old in items if not (old.get('tool') == 'activity' and old.get('url') == URL and old.get('arguments', {}).get('thread') == args['thread'])]
        if tool == 'save_checkpoint':
            # Only a draft of the same revision is replaced; others stay for the server to judge.
            items = [old for old in items if not (old.get('url') == URL and same_checkpoint(old, entry))]
        rewrite(items + [entry])

def flush():
    if not TOKEN or not safe_url(URL) or not DATA.exists():
        return
    secure_data()
    with os.fdopen(open_file('outbox.flush.lock', os.O_CREAT | os.O_RDWR), 'r+') as flusher:
        try:
            fcntl.flock(flusher, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        with os.fdopen(open_file('outbox.lock', os.O_CREAT | os.O_RDWR), 'r+') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            items = load()
            rewrite(items)
        for item in items:
            if item.get('url') != URL:
                continue
            state = disabled(item.get('cwd') or '', item.get('session_id') or '')
            if state is None:
                continue
            if state:
                action, revision = 'drop', None
            else:
                action, revision = None, None
            if action is None:
                if item.get('tool') == 'activity':
                    path, payload = '/api/agent/activity', {**item['arguments'], 'captured_at': datetime.fromtimestamp(item['time'], timezone.utc).isoformat()}
                else:
                    path = '/mcp/'
                    payload = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': item['tool'], 'arguments': item['arguments']}}
                status, body = request(path, json.dumps(payload).encode())
                action, revision = outcome(status, body, item['tool'])
            if action == 'stop':
                break
            if action == 'keep':
                continue
            with os.fdopen(open_file('outbox.lock', os.O_CREAT | os.O_RDWR), 'r+') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                current = load()
                if item in current:
                    current.remove(item)
                if item.get('tool') == 'save_checkpoint' and isinstance(revision, int):
                    for newer in current:
                        if newer.get('url') == item.get('url') and same_checkpoint(newer, item) and newer.get('time', 0) >= item['time']:
                            newer['arguments']['expected_revision'] = revision
                rewrite(current)

def main():
    if len(sys.argv) != 2:
        return
    if sys.argv[1] == 'flush':
        flush()
    elif sys.argv[1] == 'ack-activity':
        item = json.load(sys.stdin)
        if DATA.exists() and item.get('thread'):
            secure_data()
            with os.fdopen(open_file('outbox.lock', os.O_CREAT | os.O_RDWR), 'r+') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                rewrite([old for old in load() if not (old.get('tool') == 'activity' and old.get('url') == URL and old.get('arguments', {}).get('thread') == item['thread'] and old.get('arguments', {}).get('tool_calls', 0) <= item.get('tool_calls', 0) and old.get('arguments', {}).get('prompts', 0) <= item.get('prompts', 0))])
    elif sys.argv[1] in ('add', 'hook'):
        item = json.load(sys.stdin)
        if sys.argv[1] == 'hook':
            match = re.fullmatch(r'mcp__plugin_telar_telar__(save_memory|save_memories|save_checkpoint|finish_checkpoint|save_decision)', item.get('tool_name', ''))
            if not match or item.get('is_interrupt') or not TOKEN or not safe_url(URL):
                return
            # The parent thread owns the workstream, so a delegated child queues no checkpoint.
            if match.group(1) in ('save_checkpoint', 'finish_checkpoint') and delegated_child():
                return
            status, _ = request('/api/capabilities', timeout=1)
            if status and status < 500:
                return
            item = {'tool': match.group(1), 'arguments': item.get('tool_input'), 'cwd': item.get('cwd'), 'session_id': item.get('session_id')}
        reason = add(item)
        if sys.argv[1] == 'add':
            print('Not queued: ' + reason if reason else 'Queued')

if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, AttributeError, http.client.HTTPException):
        if len(sys.argv) > 1 and sys.argv[1] == 'add':
            print('Not queued: unable to access or validate the outbox')
