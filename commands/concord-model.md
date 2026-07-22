物化 Concord 各 agent 的具体模型名（解决 codemoss/CC GUI 下 subagent 别名不生效的问题）。

用法：
  /concord-model apply    把当前 cc switch provider 的模型映射写进 ~/.claude/agents/*.md
  /concord-model status   显示当前 provider、映射与已物化的 model 字段
  不带参数调用则交互询问（apply / status）。

背景（为什么需要）：
  agent 文件 frontmatter 写的是档位别名（opus/sonnet/haiku），依赖 env
  ANTHROPIC_DEFAULT_OPUS_MODEL 等解析成具体模型。但 codemoss 拉起 subagent
  时不把该 env 透传，别名回退到 claude.exe 硬编码默认 claude-opus-4-8，网关 503。
  把具体名直接写进 agent 文件即可绕过（claude.exe 必读 agent 文件才能 spawn）。

apply 流程（你是主 agent，请逐步执行）：
1. 环境判定
   - 读 ~/.codemoss/config.json：
     - 不存在 → 告知用户「非 codemoss 环境，官方 CLI 下别名经 env 正常解析，无需 apply；如要写具体名请自行配置 ANTHROPIC_DEFAULT_*_MODEL」。**不要改写 agent 文件**，结束。
     - 存在 → 继续。
2. 读取当前 provider
   - current = config.claude.current
   - env = config.claude.providers[current].settingsConfig.env
   - 取 opus=env.ANTHROPIC_DEFAULT_OPUS_MODEL、sonnet=env.ANTHROPIC_DEFAULT_SONNET_MODEL、haiku=env.ANTHROPIC_DEFAULT_HAIKU_MODEL
   - 三者皆空 → 报错并停下。
3. 交叉校验
   - 读 ~/.claude/settings.json 的 codemossProviderId，若与 current 不一致 → 警告用户（以 config.json 为准），建议重启 CC GUI。
4. 物化（用 Edit 工具改 ~/.claude/agents/*.md 的 model: 字段，只改 frontmatter 第一行 model:）
   - planner           → opus 档具体名
   - plan-reviewer     → sonnet 档具体名
   - implementer       → sonnet 档具体名
   - code-reviewer     → opus 档具体名
   - summarizer        → haiku 档具体名
   - 某档位无映射则跳过该 agent 并提示。
5. 写指纹文件 ~/.claude/.concord-model-sync.json：
   { "providerId": current, "opus":..., "sonnet":..., "haiku":... }
6. 报告：哪些 agent 改成了什么、是否需重启 CC GUI（改了就提示重启）。

注意：
- 不要改 concord/ 源仓库里的 agent（那里必须保持别名，可分享）。
- 只改部署态 ~/.claude/agents/*.md，这是本地产物，不进 git。
- 切了 cc switch 的 provider 后，重跑一次 /concord-model apply 即可（或等 triage 开工自动自检）。
- 想恢复别名（如改用官方 CLI）：把 model: 改回 opus/sonnet/haiku，或删除 ~/.claude/.concord-model-sync.json 后让 triage 不再自检。
