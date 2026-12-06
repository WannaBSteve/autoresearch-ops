# 架构：Git 原生的学术 Autoresearch 控制面

## 结论

最稳妥的方案不是让多个 agent 长时间自由对话，而是让一个主代理拥有状态机和合并权，其他代理只交付可验证的证据包、独立分支、复现报告或审查收据。GitHub Issue 是共享讨论面，Git 仓库是长期记忆，Pull Request 是隔离与审查面，CI 是确定性门禁。

```mermaid
flowchart LR
  I[GitHub Issue<br/>问题、范围、预算] --> L[Lead agent<br/>状态与决策]
  L --> S1[Evidence scout A]
  L --> S2[Evidence scout B]
  L --> S3[Baseline scout]
  S1 --> E[Evidence + claim ledgers]
  S2 --> E
  S3 --> E
  E --> W[Implementer<br/>isolated worktree/branch]
  W --> R[Reproducer<br/>clean environment]
  W --> V[Independent reviewer<br/>diff + receipts]
  R --> V
  V --> G[GitHub CI gate]
  G --> H[Human merge / publish gate]
```

## 为什么这样拆

多代理只有在子任务可并行、结果可单独验证时才有稳定收益。文献检索、基线枚举、独立审查和复现天然符合；连续的实验调试、共享状态更新和同一文件修改不符合。主代理集中协调可以限制错误传播，而 worktree/branch 让每个写入者拥有隔离的文件系统和 diff。

这个设计同时采用了几条已经被反复验证的工程模式：

- 把任务规格、计划、约束和状态放进仓库，避免长会话漂移；
- 将研究循环收缩成“提出可证伪假设 -> 运行固定命令 -> 读取客观指标 -> 保留或回滚”；
- 让审查者只读作者 diff，避免作者和审查者共享同一盲点或互相覆盖；
- 让机器门禁验证引用关系、实验收据和审查身份，而不是仅依赖 LLM 自报完成；
- 将高风险动作留给人类批准。

## 两种运行方式

### 交互式、本地优先（推荐起点）

用 Codex 的主任务作为 lead，在当前仓库内按需派发短期 subagent。实现任务使用独立 worktree；reviewer 读取 PR/diff；所有交接都先写入或验证仓库收据。这种方式不需要额外的代理编排服务，最适合个人或小团队先跑通课题。

### 程序化、长期运行

当需要 webhook、队列、定时运行、远程 sandbox、跨会话状态或可观测性时，把相同协议放在 OpenAI Agents SDK/Agents API 上。若必须跨模型供应商并编排复杂的可恢复 DAG，可把运行时换成 LangGraph；ledger、review receipt 和 GitHub gate 保持不变。

## 角色与权限

### Lead

独占 `STATE.json` 和合并权。Lead 选择下一步、验证 scout 输出、记录证据、分配独立实验、处理冲突并决定 phase。Lead 不得自审通过。

### Evidence scout

只读。每次只回答一个窄问题，返回稳定 URL、定位信息、摘要、冲突和未知项。Scout 不直接修改共享 ledger；这样可以并行运行，也不会让错误证据自动进入事实层。

### Implementer

每个假设一个 branch/worktree。实现者必须记录基线、命令、种子、指标、产物和失败尝试。实验的“完成”是收据可验证，不是 agent 说完成。

### Reproducer

在干净环境重跑作者命令，核对环境、产物和指标容差。复现者不修作者代码。

### Reviewer

Reviewer 不能是课题 owner/作者。它检查来源追踪、复现性、统计有效性、范围纪律，并以阻塞 findings 或 pass receipt 结束。收据保存不可变的 40 位 commit SHA 与 reviewed path 清单；清单默认是 `research/<slug>/`，涉及共享源码时 reviewer 必须显式加入。覆盖路径在作者 commit 之后若出现实现变更，旧 review 自动失效；其他课题或无关文档可以继续演进。

## 同一课题如何直接讨论

最直接的持久化方式是“一课题一 Issue”：主代理发布问题和候选决策，其他 agent/human 在同一线程回复；被接受的事实写入 ledger，被接受的决策写入 `BRIEF.md`。Issue 保留争论和上下文，仓库只保留当前可执行共识。

实时 agent-to-agent 对话只用于澄清，不应成为唯一记忆。真实实践反馈显示，把结果在聊天历史中层层转述会造成信息损失和上下文膨胀，而共享文件工作区显著缓解了问题。因此本协议要求所有跨角色交接都落成结构化 packet。

## Phase 门禁

- `scoping`：问题、非目标、预算、完成标准已冻结。
- `evidence`：可并行收集证据；主张仍可保持 `uncertain`。
- `experiment`：已有明确假设、基线和客观指标。
- `review`：作者停止修改，复现者和 reviewer 读取固定 commit。
- `ready`：所有机器合同通过，独立 review pass。
- `closed`：课题完成或明确终止，并保留可解释的最终状态。

进入 `ready` 不等于允许投稿、公开发布、使用敏感数据或继续高成本计算；这些仍是人类门禁。

## GitHub 设置建议

仓库创建后建议保护 `main`：要求 Pull Request、至少一个独立 review、`research-gate` 成功、过期 review 在新 commit 后失效，并禁止直接 push。GitHub App 连接通常没有管理权限，因此这一步可能需要仓库 owner 在 Settings 中完成。
