"""Record the tracked distribution files so a new installation can detect local edits."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
RECORD = "scripts/release.json"


def main():
    names = subprocess.check_output(["git", "ls-files", "--cached", "-z", "--", "."], cwd=ROOT)
    hashes = {}
    for name in sorted(names.decode("utf-8").split("\0")):
        if not name or name == RECORD:
            continue
        file = ROOT / name
        if not file.is_file() or file.is_symlink():
            raise ValueError(f"请先核对受版本管理的文件 {name}")
        hashes[name] = hashlib.sha256(file.read_bytes()).hexdigest()
    if "scripts/update_skill.py" not in hashes:
        raise ValueError("请先将新增的 Skill 文件加入 Git")
    (ROOT / RECORD).write_bytes((json.dumps(hashes, indent=2, sort_keys=True) + "\n").encode())
    print(f"已记录 {len(hashes)} 个 Skill 文件的初始校验值。")


if __name__ == "__main__":
    main()
