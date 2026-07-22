#!/usr/bin/env python3
# ============================================================================
# Concord 模型物化脚本  (apply-models.py)
# ----------------------------------------------------------------------------
# 作用：读 cc switch 当前激活 provider 的 env（ANTHROPIC_DEFAULT_OPUS/SONNET/
#       HAIKU_MODEL），把具体模型名物化进部署态 agent 文件
#       ~/.claude/agents/*.md 的 model: 字段。
#
# 为什么需要它：codemoss/CC GUI 在拉起 subagent 时不把 settings.json 的 env
#       透传给子进程，导致 agent frontmatter 的别名 opus/sonnet/haiku 回退到
#       claude.exe 二进制硬编码默认（claude-opus-4-8），网关 503。把具体名直接
#       写进 agent 文件即可绕过（claude.exe 必读 agent 文件才能 spawn）。
#
# 兼容性：
#   - 仅当存在 ~/.codemoss/config.json（codemoss/cc switch 环境）才执行。
#   - 官方 Claude Code CLI 下别名经 env 正常解析，无需 apply，脚本直接跳过。
#
# 用法：
#   python3 scripts/apply-models.py        # 自动检测 codemoss 环境并 apply
# ============================================================================

import json
import os
import re
import sys

HOME = os.path.expanduser("~")
CODEMOSS = os.path.join(HOME, ".codemoss", "config.json")
SETTINGS = os.path.join(HOME, ".claude", "settings.json")
AGENTS_DIR = os.path.join(HOME, ".claude", "agents")
SYNC_MARK = os.path.join(HOME, ".claude", ".concord-model-sync.json")

# agent -> 档位（必须与 concord/agents/*.md 的 model: 字段保持一致）
AGENTS = {
    "planner": "opus",
    "plan-reviewer": "sonnet",
    "implementer": "sonnet",
    "code-reviewer": "opus",
    "summarizer": "haiku",
}


def log(msg):
    print(msg, flush=True)


def main():
    # ---- 1. codemoss 环境检测 ----
    if not os.path.isfile(CODEMOSS):
        log("[跳过] 未检测到 ~/.codemoss/config.json（非 codemoss/cc switch 环境）。")
        log("        官方 Claude Code CLI 下别名经 env 正常解析，无需 apply。")
        log("        如需用具体模型名，请在 settings.json 自行配置 ANTHROPIC_DEFAULT_*_MODEL。")
        sys.exit(0)

    with open(CODEMOSS, encoding="utf-8") as f:
        cc = json.load(f)
    claude = cc.get("claude", {})
    current = claude.get("current")
    providers = claude.get("providers", {})
    if not current or current not in providers:
        log(f"[错误] codemoss current={current!r} 无效或未配置 provider。")
        sys.exit(1)
    env = providers[current].get("settingsConfig", {}).get("env", {})

    # ---- 2. 交叉校验 settings.json ----
    if os.path.isfile(SETTINGS):
        try:
            with open(SETTINGS, encoding="utf-8") as f:
                st = json.load(f)
            st_pid = st.get("codemossProviderId")
            if st_pid and st_pid != current:
                log(f"[警告] settings.json 的 codemossProviderId={st_pid!r} 与 config.json current={current!r} 不一致，")
                log("        将以 config.json 为准继续；若结果异常请重启 CC GUI 使配置生效。")
        except Exception:
            pass

    # ---- 3. 解析三档 ----
    tiers = {
        "opus": env.get("ANTHROPIC_DEFAULT_OPUS_MODEL"),
        "sonnet": env.get("ANTHROPIC_DEFAULT_SONNET_MODEL"),
        "haiku": env.get("ANTHROPIC_DEFAULT_HAIKU_MODEL"),
    }
    if not any(tiers.values()):
        log("[错误] 当前 provider 未配置 ANTHROPIC_DEFAULT_OPUS/SONNET/HAIKU_MODEL，无法映射。")
        sys.exit(1)

    # ---- 4. 物化 ----
    changed = []
    for name, tier in AGENTS.items():
        target = tiers.get(tier)
        if not target:
            log(f"  [跳过] {name}: 档位 {tier} 在当前 provider 无映射，保留原 model。")
            continue
        path = os.path.join(AGENTS_DIR, f"{name}.md")
        if not os.path.isfile(path):
            log(f"  [跳过] {name}: 找不到 {path}（Concord 未安装？）。")
            continue
        with open(path, encoding="utf-8") as f:
            content = f.read()
        new_content, n = re.subn(r"(?m)^model:\s*.*$", f"model: {target}", content, count=1)
        if n == 0:
            log(f"  [跳过] {name}: 未找到 frontmatter 的 model: 字段。")
            continue
        if new_content != content:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_content)
            changed.append((name, target))
            log(f"  [OK] {name}: {tier} -> {target}")
        else:
            log(f"  [不变] {name}: 已是 {target}")

    # ---- 5. 写指纹（供 triage 开工 check-if-stale）----
    mark = {
        "providerId": current,
        "opus": tiers["opus"],
        "sonnet": tiers["sonnet"],
        "haiku": tiers["haiku"],
    }
    with open(SYNC_MARK, "w", encoding="utf-8") as f:
        json.dump(mark, f, ensure_ascii=False, indent=2)

    log("")
    if changed:
        log(f"apply 完成，已物化 {len(changed)} 个 agent。重启 CC GUI 使生效。")
    else:
        log("无需变更（已是当前 provider 的模型）。")


if __name__ == "__main__":
    main()
