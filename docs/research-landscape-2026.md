# 2026 学术 Autoresearch / Multi-Agent 框架调研

调研快照：2026-12-06。Stars 只作为社区规模信号，不作为质量结论；最终判断同时考虑维护状态、可恢复性、隔离、可观测性、学术证据链、复现门禁、真实 issue 和迁移风险。

## 最终选择

最终采用最小共享记忆，而不是再造一个多 Agent 控制平台：每个课题只有可随时改写的 `PROGRESS.md` 和按时间追加的 `DISCUSSION.md`。Codex、Claude、Gemini 或人类都读取同一进展；主 Agent 负责综合，其他参与者自由挑战假设、提出替代解释或新实验。

GitHub 只负责跨 session 保存和同步。Issue、branch 和 PR 都是可选协作面，不是进入研究的门槛。只有在真实需求出现后才逐层增加工具：

1. 需要程序化长期运行、tracing 或远程 sandbox 时，再接 OpenAI Agents SDK/Agents API。
2. 需要跨供应商复杂 DAG 和 checkpoint/interrupt 时，再选择 LangGraph。
3. 需要科学文献检索时接 PaperQA2；网络深研可接 GPT Researcher/STORM。
4. 有快速客观指标的窄实验可采用 Karpathy `autoresearch` 的固定预算与保留/回滚模式。
5. AI Scientist v2、Agent Laboratory 和 OpenHands 作为可选实验或实现 Agent，不成为日常讨论的控制面。

## 关键候选

### OpenAI Agents SDK / Agents API：程序化运行时首选

[openai/openai-agents-python](https://github.com/openai/openai-agents-python) 在快照时约 31.1k stars、33 个 open issues，持续更新。SDK 提供 agent-as-tool/handoff、guardrail、session、human-in-the-loop 和内置 tracing；[Agents API](https://developers.openai.com/api/docs/guides/agents-api/overview) 进一步提供托管 Codex harness、持久 session、上下文压缩、恢复、sandbox/MCP 和 subagent。它抽象较少，适合把本仓库协议程序化。

限制：它不会自动提供科学有效性、引用真实性或复现规范；这些必须由本仓库合同和 reviewer 实现。官方文档也明确区分 guardrail 与实际工具副作用，因此高风险动作仍要使用工具级权限和人类批准。

### LangGraph：复杂、跨供应商持久编排的备选

[langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) 约 45.9k stars，强调 durable execution、checkpoint、interrupt、memory 和 human-in-the-loop。它适合需要显式状态图、长周期恢复和供应商中立的团队。

代价是编排复杂度更高，且持久化语义仍需要认真设计。真实 issue 包括长工具调用从 checkpoint [被静默重复执行](https://github.com/langchain-ai/langgraph/issues/7417)，以及崩溃恢复顺序相关的 [durability 争议](https://github.com/langchain-ai/langgraph/issues/8039)。所以外部副作用必须幂等，不能把 checkpoint 当成 exactly-once 保证。

### Karpathy autoresearch：最值得复制的实验循环，不是通用框架

[karpathy/autoresearch](https://github.com/karpathy/autoresearch) 约 101k stars。它最有价值的不是 agent 数量，而是强约束：只改一个文件、固定五分钟预算、只看一个客观指标、每轮保留或回滚、完整实验日志。这是低漂移 autoresearch 的优秀最小模式。

限制同样清楚：默认只支持单 NVIDIA GPU/H100 风格环境，结果与本机平台绑定，并且只适用于有快速、客观 evaluator 的窄问题。我们借用其实验合同，不复制其领域假设。

### PaperQA2：科学文献证据层首选组件

[Future-House/paper-qa](https://github.com/Future-House/paper-qa) 约 9.7k stars，Apache-2.0，仍在活跃更新，聚焦科学文档上的高准确 RAG 与引用。它适合作为 evidence scout 的工具。

它不应拥有主代理和合并权限。真实 issue 显示本地模型、索引缓存和 provider 配置仍会产生摩擦，例如本地配置仍访问 OpenAI 的 [回归问题](https://github.com/Future-House/paper-qa/issues/1321)。因此接入时必须固定版本、保存原始 source URL/locator，并在 ledger 层复核引用。

### STORM 与 GPT Researcher：报告/网络深研组件

[stanford-oval/storm](https://github.com/stanford-oval/storm) 约 32k stars，擅长多视角检索和带引用长报告；[assafelovic/gpt-researcher](https://github.com/assafelovic/gpt-researcher) 约 31k stars、Apache-2.0，更新活跃且 provider/MCP 生态广。两者都适合生成候选证据和综述草稿，但都不能替代论文阅读、实验或审查。

### AI Scientist v1/v2：能力强但不适合作为稳定底座

[SakanaAI/AI-Scientist](https://github.com/SakanaAI/AI-Scientist) 约 15.1k stars；[AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2) 约 7.6k stars。v2 用 agentic tree search 覆盖假设、实验、分析和论文写作，并产生了 workshop 级结果；其论文是重要研究里程碑。

但官方 README 自己说明：v2 在有强模板时不一定优于 v1，探索更广但成功率更低；它要求 Linux、NVIDIA CUDA/PyTorch，安装可达一小时，并会执行 LLM 生成代码，官方要求 sandbox。真实 issue 还包括 [流程卡住](https://github.com/SakanaAI/AI-Scientist-v2/issues/34)、[超时中止](https://github.com/SakanaAI/AI-Scientist-v2/issues/4) 和 v1 的 [WSL 反复崩溃](https://github.com/SakanaAI/AI-Scientist/issues/174)。结论是把它作为 ML 自动科研实验台，而不是日常通用协调层。

### Agent Laboratory：研究角色拆分的参考实现

[SamuelSchmidgall/AgentLaboratory](https://github.com/SamuelSchmidgall/AgentLaboratory) 约 6k stars，覆盖文献、实验、写作，并支持 checkpoint。它说明端到端科研角色可以产品化，也提醒模型能力、成本与人工 notes 对结果高度敏感。维护活跃度和生态规模低于通用运行时，因此更适合作为 protocol 参考。

### CrewAI：快速角色原型可用，核心科研控制面不推荐

[crewAIInc/crewAI](https://github.com/crewAIInc/crewAI) 约 61.6k stars，role/task 抽象很直观。但大型 issue 面暴露了生产控制问题：重试可能导致工具副作用重复执行的 [idempotency 缺口](https://github.com/crewAIInc/crewAI/issues/5802)，以及自定义模型出现“看似调用工具但实际伪造观察”的 [问题报告](https://github.com/crewAIInc/crewAI/issues/3154)。学术工作尤其不能把拟真的 agent 对话当作证据，因此不选作基础层。

### AutoGen：不再作为新项目选择

[microsoft/autogen](https://github.com/microsoft/autogen) 约 62k stars，但仓库在快照时已 archived。微软已提供 [从 AutoGen 迁移到 Microsoft Agent Framework 的官方指南](https://learn.microsoft.com/agent-framework/migration-guide/from-autogen)。对新工作流而言，直接选择仍受支持的运行时更稳妥。

### OpenHands：实现代理，不是科研方法框架

[OpenHands/OpenHands](https://github.com/OpenHands/OpenHands) 约 95k stars，适合在 sandbox 中执行软件工程任务。它可以充当 implementer，但科学问题、证据链、实验设计和独立审查仍需外层协议。

## 研究和真实实践给出的反例

### 多代理并不自动更强

[Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657) 对五类框架、150+ 任务进行人工分析，归纳出规格/设计、agent 间失配、验证/终止三大类 14 种失败模式。简单加强角色描述或编排并不能消除大部分问题。

[Towards a Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296) 在固定预算下比较单代理、独立、集中、分散和混合拓扑：并行任务可受益，顺序推理中的多代理普遍退化，独立 agent 的错误传播显著高于集中协调。这直接支持“一个 lead + 有界并行 + 独立验证”。

### 自动科研仍需窄 evaluator 和人类门禁

[The AI Scientist-v2](https://arxiv.org/abs/2504.08066) 证明了端到端自动科研的上限，但评价样本仍集中在 ML 实验和三篇 workshop 投稿。它不能推出跨学科稳定性。

真实开发者分享也指出，把不同 agent 的结果只通过聊天历史传递会快速丢信息并膨胀上下文；改成共享文件工作区后明显改善。[原帖](https://www.reddit.com/r/FunMachineLearning/comments/1ucxmaj/we_built_an_opensource_multiagent_system_that/) 与 OpenAI 关于 [长周期任务持久项目记忆](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex) 的建议一致。

## 可替换边界

本仓库刻意把共享记忆与 Agent 运行时分离。未来可以把 Codex 换成 Claude、Gemini、Agents SDK、LangGraph、OpenHands 或其他执行器：参与者读取 `PROGRESS.md`，把外部视角写入 `DISCUSSION.md`，主 Agent 再把真正改变判断的信息综合回进展。需要更严格的证据、复现或审查时，可以针对具体课题增加，而不把所有课题预先工程化。
