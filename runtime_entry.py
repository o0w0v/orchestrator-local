"""Console stdio entry for bundled MCP; never writes UI messages to stdout."""
import argparse
from pathlib import Path
import sys

from orchestrator_local.paths import default_config


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['mcp', 'service', 'call'])
    p.add_argument('--config', type=Path, default=default_config())
    p.add_argument('--background', action='store_true')
    p.add_argument('--status', action='store_true')
    p.add_argument('--stop', action='store_true')
    p.add_argument('--tool')
    p.add_argument('--arguments-file',type=Path)
    p.add_argument("--chat-file", nargs=3, metavar=("PATH","SHA256","SUBMISSION"))
    p.add_argument("--pause-gemma", action="store_true")
    p.add_argument('--review-job', nargs=2, metavar=('JOB_ID', 'CANDIDATE_HASH'))
    args = p.parse_args(argv)
    if args.review_job and (args.mode != 'mcp' or not args.chat_file or args.pause_gemma):
        p.error('--review-job requires mcp and --chat-file alone')
    if args.mode=='call':
        import json
        from orchestrator_local.tool_bridge import invoke
        if not args.tool:p.error('call requires --tool')
        try:result=invoke(args.config,args.tool,args.arguments_file)
        except Exception as exc:
            print(json.dumps({'error':str(exc)[:1200]},ensure_ascii=True));raise SystemExit(1)
        print(json.dumps(result,ensure_ascii=True));return
    from orchestrator_local.core import read_settings
    settings = read_settings(args.config)
    if args.mode == 'mcp':
        from orchestrator_local.server import create_server
        from orchestrator_local.chat_file import ChatFile
        if args.review_job:
            from orchestrator_local.host_first import review_server
            review_server(args.config, ChatFile.from_args(args.chat_file), *args.review_job).run(transport='stdio')
            return
        create_server(args.config, pause_gemma=args.pause_gemma, chat_file=ChatFile.from_args(args.chat_file) if args.chat_file else None).run(transport='stdio')
    else:
        from orchestrator_local.service import serve, status
        import asyncio
        import json
        folder = Path(settings['data_dir']) / 'runtime'
        folder.mkdir(parents=True, exist_ok=True)
        if args.status:
            print(json.dumps(status(settings))); return
        if args.stop:
            (folder / 'service.stop').write_text('stop', encoding='utf8'); return
        # A windowed executable has no console handles, including at login.
        previous = sys.stdout, sys.stderr
        with (folder / 'desktop-service.stdout.log').open('a', encoding='utf8', buffering=1) as stdout, (folder / 'desktop-service.stderr.log').open('a', encoding='utf8', buffering=1) as stderr:
            try:
                sys.stdout, sys.stderr = stdout, stderr
                asyncio.run(serve(settings))
            finally:
                sys.stdout, sys.stderr = previous


if __name__ == '__main__':
    main()
