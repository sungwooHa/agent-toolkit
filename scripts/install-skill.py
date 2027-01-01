"""Install exactly one standalone skill from this checkout."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
COMMON = {"app-scope", "debate", "design-divergence", "stats"}
SUPPORTED = {
    "claude": COMMON | {"bot-memory", "intent-alignment"},
    "codex": COMMON | {"intent-alignment"},
    "orca": {"app-scope", "bot-memory", "debate", "intent-alignment", "stats"},
}


def copy_skill(src, dest):
    # Include only versioned runtime files, even in a checkout with local drafts.
    names = subprocess.check_output(["git", "ls-files", "-z", "--", "."], cwd=src).split(b"\0")
    files = [Path(os.fsdecode(name)) for name in names if name]
    if Path("SKILL.md") not in files:
        raise ValueError(f"Git 클론에서 스킬 원본을 확인할 수 없습니다: {src}")
    for rel in files:
        path = src / rel
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"설치할 파일을 읽을 수 없습니다: {path}")
    dest.mkdir()
    try:
        for rel in files:
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / rel, dest / rel)
    except BaseException:
        shutil.rmtree(dest)
        raise


def install(args):
    if args.name is None:
        print(f"{args.agent}: " + ", ".join(sorted(SUPPORTED[args.agent])))
        print("설치: ./install.sh --agent <claude|codex|orca> <스킬 이름>")
        return
    if args.name not in SUPPORTED[args.agent]:
        raise ValueError(f"{args.agent} 지원 스킬: " + ", ".join(sorted(SUPPORTED[args.agent])))
    if args.agent != "claude" and (args.copy or args.force or args.dry_run):
        raise ValueError("--copy, --force, --dry-run 옵션은 Claude 로컬 설치용입니다.")
    if args.agent == "orca":
        script = ROOT / "integrations/orca/install-skill.sh"
        os.execv(script, [str(script), args.name])
    if args.agent == "codex" and args.name == "intent-alignment":
        script = ROOT / "integrations/codex/install-intent-alignment.sh"
        os.execv(script, [str(script)])

    if args.agent == "claude":
        config = os.environ.get("CLAUDE_CONFIG_DIR") or os.environ.get("CLAUDE_HOME")
        parent = (Path(config) if config else Path.home() / ".claude") / "skills"
    else:
        parent = Path.home() / ".agents/skills"
    src = ROOT / "skills" / args.name
    dest = parent / args.name
    if not (src / "SKILL.md").is_file():
        raise ValueError(f"스킬 원본 누락: {src}")
    if not args.copy and dest.is_symlink() and dest.resolve() == src:
        print(f"이미 연결됨: {dest}")
        return
    exists = os.path.lexists(dest)
    if exists and not args.force:
        raise ValueError(f"기존 파일을 보존했습니다. 대상 경로를 먼저 확인하세요: {dest}")
    if args.dry_run:
        print(f"{'복사' if args.copy else '연결'} 예정: {src} → {dest}")
        return
    parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if exists:
        # Claude discovers every directory under skills/, including backup copies.
        backups = parent.parent / "skill-backups"
        backups.mkdir(exist_ok=True)
        backup = backups / f"{dest.name}.bak.{uuid.uuid4().hex}"
        dest.rename(backup)
        print(f"백업: {backup}")
    try:
        if args.copy:
            copy_skill(src, dest)
        else:
            dest.symlink_to(src, target_is_directory=True)
    except BaseException:
        if backup and not os.path.lexists(dest):
            backup.rename(dest)
        raise
    print(f"설치 완료: {dest}")


def main():
    parser = argparse.ArgumentParser(prog="./install.sh", description=__doc__)
    parser.add_argument("--agent", choices=SUPPORTED, default="claude")
    parser.add_argument("--copy", action="store_true", help="Claude에 원본을 복사합니다")
    parser.add_argument("--force", action="store_true", help="기존 Claude 설치를 백업하고 교체합니다")
    parser.add_argument("--dry-run", action="store_true", help="Claude 설치 경로만 확인합니다")
    parser.add_argument("name", nargs="?")
    try:
        install(parser.parse_args())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
