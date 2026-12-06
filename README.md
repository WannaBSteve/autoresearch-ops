# Autoresearch Ops

一套面向学术 autoresearch 的轻量、可审计工作流：主代理负责课题决策与合并，侦察代理并行收集证据，实现代理在独立分支/工作树中做实验，审查代理只审 diff，复现代理在干净环境重跑。GitHub Issue 承载讨论，仓库文件保存长期记忆，Pull Request 与 CI 充当合并门禁。

它不是另一个“角色扮演式多代理框架”。核心原则是：

- 单一课题有一个主代理和一个明确的状态机；
- 并行只用于能够独立验证的工作；
- 同一个可变文件同一时间只有一个写入者；
- 结论必须能追溯到证据，实验必须能追溯到命令、随机种子和产物；
- 作者与审查者身份分离；
- 聊天是临时通信层，Git 是持久化事实层。

## 快速开始

要求：Python 3.9+、Git。运行时本身只有 Python 标准库依赖。

```bash
./scripts/researchctl init \
  --slug my-topic \
  --title "My research topic" \
  --question "What falsifiable question are we answering?" \
  --owner lead-agent

./scripts/researchctl status --slug my-topic
./scripts/researchctl validate --slug my-topic
```

记录证据、主张或实验时，先准备一个 JSON 对象，再写入 append-only ledger：

```bash
./scripts/researchctl record --slug my-topic --kind evidence --file evidence.json
./scripts/researchctl record --slug my-topic --kind claim --file claim.json
./scripts/researchctl record --slug my-topic --kind experiment --file experiment.json
```

完成实现与复现后，由不同身份的代理写入审查结果：

```bash
./scripts/researchctl review \
  --slug my-topic \
  --reviewer reviewer-agent \
  --reviewed-commit "$(git rev-parse HEAD)" \
  --reviewed-path src/path-touched-by-this-topic \
  --verdict pass \
  --checks source_traceability,reproducibility,statistical_validity,scope_discipline

./scripts/researchctl set-phase --slug my-topic --phase ready
./scripts/researchctl validate --slug my-topic
```

`--reviewed-path` 可重复；默认冻结 `research/<slug>/`，课题若修改了共享源码或配置，必须把那些路径一并加入。把 `review.json` 和 `review -> ready` 的 `STATE.json` 作为同一个独立 commit（必须是作者 commit 的直接子提交），再运行最终验证。`ready` 阶段会强制检查：scoping 占位符已被替换，所有已支持/已反驳主张都有带定位信息的证据，已完成实验有命令、种子、指标和真实文件产物，审查者既不是课题 owner 也不是完成实验的作者，四类审查均通过，审查收据不可改写，且审查覆盖路径在固定 SHA 后没有实现变更。无 Git 仓库或伪造提交会 fail closed；其他课题与无关文档的后续提交不会让旧 review 失效。

## 推荐协作方式

1. 用 GitHub Issue 创建课题，冻结问题、非目标、预算和完成标准。
2. 主代理初始化 `research/<slug>/`，并把独立的文献检索、基线调查或数据核验任务交给侦察代理。
3. 侦察代理不改共享状态，只返回 evidence packet；主代理选择性写入 ledger。
4. 每个实验在独立 worktree/branch 中执行；只有主代理合并。
5. 独立审查代理只读取 PR diff、ledger 和实验产物，提交 review receipt，不直接修作者分支。
6. 复现代理在干净 worktree/container 中重跑；CI 执行同一套确定性门禁。
7. 人类在合并、公开发布、论文投稿或高成本计算前做最终批准。

详细协议见 `AGENTS.md`、`.agents/skills/autoresearch-ops/SKILL.md` 与 `docs/architecture.md`。框架调研和选择依据见 `docs/research-landscape-2026.md`。

## 本仓库解决什么

- 同一课题下，多代理如何讨论而不靠转述造成信息损失；
- 主代理实现、其他代理无缝 review 的分支与收据协议；
- 长周期研究如何在上下文压缩或会话结束后继续；
- 如何阻止“有论文感的文字”在没有证据/复现实验时进入 ready；
- 如何把本地 Codex 协作和 GitHub PR/Issue 连接起来。

## 不解决什么

- 不替代领域专家、伦理审查、统计审查或人工投稿决定；
- 不默认允许代理访问任意网络、密钥、付费算力或外部发布渠道；
- 不保证自动产生新颖科研结论；
- 不把所有任务强行拆成多代理。

## 测试

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
./scripts/researchctl validate
```

## License

MIT
