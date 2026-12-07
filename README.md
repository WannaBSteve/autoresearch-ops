# Autoresearch Ops

这不是一个多 Agent 框架，只是一个让 Codex、Claude、Gemini 或人类共享研究进展、互相质疑并随时调整方向的 GitHub 工作区。

每个课题把不同用途的记忆分开维护：

- `PROGRESS.md`：当前最好的理解、关键结论、风险和下一步；任何结论都可以被改写。
- `DISCUSSION.md`：不同 Agent 的异议、替代解释和新方向，按时间追加。
- `RELATED_WORK.md`：默认用三类研究脉络持续积累文献、证据、可复用思路和局限。
- `INTRO.md`：维护从 motivation 与证据，到 non-trivial goal，再到关键 challenges 的叙事链。
- `experiments/`：每个 RQ 一份可直接填写的实验表；方法、逐次运行数据和产物链接都留在这里。

实验运行与 Agent 协同可选用 [本地 Research Ops 前端](docs/dashboard.md)：矩阵、运行详情、失败原因、待决策事项和资源快照集中展示。它只读取仓库外的小型状态记录；大文件、研究结果和实际执行逻辑仍各归其位。Nirvana 现有远端实验可通过只读 SSH 适配器接入。

GitHub 保存跨 session 记忆。主 Agent 不需要维护状态机；其他 Agent 也不需要加入固定 crew。

## 新建课题

```bash
cp -R templates/topic research/my-topic
```

然后修改 `research/my-topic/PROGRESS.md` 顶部的标题和问题，提交并推送即可。

为第一个研究问题创建实验表：

```bash
cp templates/RQ.md research/my-topic/experiments/RQ-001.md
```

在 `experiments/INDEX.md` 加一行索引。后续同一 RQ 的每次运行都追加到该 RQ 文件的 Runs 表，不要把实验方法或原始数据塞进 `PROGRESS.md`。

## 日常循环

1. 主 Agent 读取 `PROGRESS.md`、`DISCUSSION.md`；按任务读取 `RELATED_WORK.md`、`INTRO.md` 或对应 RQ 文件。
2. 随时让 Claude、Gemini、另一个 Codex session 或人类读取同样内容，把不同意见追加到 `DISCUSSION.md`。
3. 实验 Agent 维护对应 RQ 的设计与 Runs 表，并同步 `experiments/INDEX.md`；主 Agent 只把改变判断的实验结论写入 `PROGRESS.md`。
4. 新文献进入 `RELATED_WORK.md`；只有当定位或叙事发生变化时，才同步修改 `INTRO.md`。
5. 主 Agent 下次读取这些意见和结果，明确接受、拒绝或暂存，并调整 `PROGRESS.md`。
6. `git commit && git push`。结束。

Agent 可以直接提交分支/PR，也可以把建议发给你后由主 Agent 写入。GitHub Issue 只是可选的实时讨论区，不是必需流程。

## 每次新 session 怎么说

最常用的主 Agent 提示词：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md 和 DISCUSSION.md。作为主 agent 继续这个课题。先指出我们当前最可能陷入的假设或路径依赖；任务涉及文献、Intro 或实验时，再读取 RELATED_WORK.md、INTRO.md 或对应 RQ 文件。吸收有价值的异议，更新 PROGRESS.md，完成下一项最有信息量的工作并 commit/push。
```

让 Claude / Gemini / 另一个 Agent 挑战当前方向：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md 和 DISCUSSION.md。不要默认延续当前方案；请尝试推翻核心假设，寻找遗漏证据、替代解释和更便宜的验证方式。把一段署名、带日期的意见追加到 DISCUSSION.md，不要重写 PROGRESS.md。
```

专门执行某个 RQ 的实验：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md、experiments/INDEX.md 和 experiments/RQ-xxx.md。作为实验 agent，维护该 RQ 的实验设计，执行下一项最有信息量的实验，把每次运行追加到 Runs 表并更新 INDEX.md。方法、参数、数据和产物不要写入 PROGRESS.md；只有足以改变当前判断的结论才在那里做简短摘要。完成后 commit/push。
```

更新 Related Work：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md 和 RELATED_WORK.md。围绕当前 goal 检索和核验文献，把新工作归入默认三类研究脉络之一；记录其核心思路、最强证据、可复用部分、相对我们 goal 的局限和最后核验日期。优先更新已有条目，避免重复罗列。完成后 commit/push。
```

整理 Intro 叙事：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md、RELATED_WORK.md 和 INTRO.md。按 motivation + evidence → non-trivial goal → challenges 的因果链更新 INTRO.md。每个 motivation 必须有证据，每个 challenge 必须说明为什么困难且为什么必须解决；不要把实验细节或空泛贡献口号写进来。完成后 commit/push。
```

更多可复制提示词见 [`SESSION_PROMPTS.md`](SESSION_PROMPTS.md)。框架调研背景保留在 [`docs/research-landscape-2026.md`](docs/research-landscape-2026.md)，日常使用无需阅读。

## 原则

- 当前共识不是事实，Agent 一致也不是证据。
- 每次继续前，先问“什么会让我们改变方向？”
- 新信息应改变 `PROGRESS.md`；没有新信息就不要只重复上一轮。
- 一个 RQ 对应一份实验文件；表格字段可以按课题增删，不为模板而模板。
- Related Work 默认三类即可；类别服务于定位，不为覆盖文献而无限增殖。
- Intro 必须形成“证据支持的动机 → 明确且 non-trivial 的目标 → 必须解决的挑战”。
- 公开发布、投稿、敏感数据、密钥和显著算力支出仍由人决定。

MIT License。
