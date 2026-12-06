# Autoresearch Ops

这不是一个多 Agent 框架，只是一个让 Codex、Claude、Gemini 或人类共享研究进展、互相质疑并随时调整方向的 GitHub 工作区。

每个课题只有三个清晰分开的区域：

- `PROGRESS.md`：当前最好的理解、关键结论、风险和下一步；任何结论都可以被改写。
- `DISCUSSION.md`：不同 Agent 的异议、替代解释和新方向，按时间追加。
- `experiments/`：每个 RQ 一份可直接填写的实验表；方法、逐次运行数据和产物链接都留在这里。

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

1. 主 Agent 读取 `PROGRESS.md`、`DISCUSSION.md`，需要做实验时再读 `experiments/INDEX.md` 和对应 RQ 文件。
2. 随时让 Claude、Gemini、另一个 Codex session 或人类读取同样内容，把不同意见追加到 `DISCUSSION.md`。
3. 实验 Agent 维护对应 RQ 的设计与 Runs 表，并同步 `experiments/INDEX.md`；主 Agent 只把改变判断的实验结论写入 `PROGRESS.md`。
4. 主 Agent 下次读取这些意见和结果，明确接受、拒绝或暂存，并调整 `PROGRESS.md`。
5. `git commit && git push`。结束。

Agent 可以直接提交分支/PR，也可以把建议发给你后由主 Agent 写入。GitHub Issue 只是可选的实时讨论区，不是必需流程。

## 每次新 session 怎么说

最常用的主 Agent 提示词：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md 和 DISCUSSION.md。作为主 agent 继续这个课题。先指出我们当前最可能陷入的假设或路径依赖，再吸收有价值的异议，更新 PROGRESS.md，完成下一项最有信息量的工作并 commit/push。
```

让 Claude / Gemini / 另一个 Agent 挑战当前方向：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md 和 DISCUSSION.md。不要默认延续当前方案；请尝试推翻核心假设，寻找遗漏证据、替代解释和更便宜的验证方式。把一段署名、带日期的意见追加到 DISCUSSION.md，不要重写 PROGRESS.md。
```

专门执行某个 RQ 的实验：

```text
读取 AGENTS.md、research/<课题>/PROGRESS.md、experiments/INDEX.md 和 experiments/RQ-xxx.md。作为实验 agent，维护该 RQ 的实验设计，执行下一项最有信息量的实验，把每次运行追加到 Runs 表并更新 INDEX.md。方法、参数、数据和产物不要写入 PROGRESS.md；只有足以改变当前判断的结论才在那里做简短摘要。完成后 commit/push。
```

更多可复制提示词见 [`SESSION_PROMPTS.md`](SESSION_PROMPTS.md)。框架调研背景保留在 [`docs/research-landscape-2026.md`](docs/research-landscape-2026.md)，日常使用无需阅读。

## 原则

- 当前共识不是事实，Agent 一致也不是证据。
- 每次继续前，先问“什么会让我们改变方向？”
- 新信息应改变 `PROGRESS.md`；没有新信息就不要只重复上一轮。
- 一个 RQ 对应一份实验文件；表格字段可以按课题增删，不为模板而模板。
- 公开发布、投稿、敏感数据、密钥和显著算力支出仍由人决定。

MIT License。
