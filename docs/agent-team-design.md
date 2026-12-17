# 智能体团队与工作流设计

![Annotated team and workflow](team-workflow-annotated.png)

If your Markdown viewer does not render local images, open
`team-workflow-annotated.svg` directly or use this compact fallback:

```mermaid
flowchart TB
  subgraph Ownership[Ownership & Control]
    H[Human Owner] --> OP[Orchestrator]
    OP --> HG[Harness Gates]
  end
  subgraph EA[Evidence & Analysis]
    EV[Evidence Agent] --> G1[Schema / source gate]
    G1 --> AN[Analysis Agent]
  end
  subgraph GD[Generation & Delivery]
    RP[Report Agent] --> CR[Critic Agent]
    CR -- repair --> RP
    CR -- pass --> RE[Renderer]
    RE --> VG[Verification]
  end
  subgraph DA[Durable Acceptance]
    AP[awaiting_approval] --> HA[Human approval]
    HA --> DO[HTML / PDF / manifest]
    EV --> CR
    AN --> RP
    VG --> AP
    OP -. state / retries .-> EV
  end
```

## 简短设计说明

Northstar Research 把“生成内容”和“控制是否允许继续”分开。语言模型角色负责提出分析、撰写报告和提供审查意见；Orchestrator、Python 检查、状态存储和 Human Owner 审批门控制顺序、计算、重试、恢复与释放。系统以 Pipeline 为主干，在 Report Agent 与 Critic Agent 之间加入最多两轮 Evaluator-Optimizer 修复；输入/计算/引用、渲染和交付检查可以独立复核，因此也组合了 Parallel 和 Delegation。任何 Agent 都不能绕过数值门、Critic 门或人工批准门。

## 智能体分组

| 组 | 包含角色 | 组职责 |
|---|---|---|
| Control Group | Orchestrator、State Store、Harness Gates | 调度阶段、维护状态、执行预算和硬规则 |
| Evidence & Analysis Group | Evidence Agent、Analysis Agent | 把原始 CSV/PDF 变成有来源标识的已检查指标 |
| Generation Group | Report Agent、Renderer Agent | 根据已检查证据起草叙事并渲染 HTML/PDF |
| Assurance Group | Critic Agent、Verification Gate | 独立发现错误、要求修复、验证最终工件 |
| Ownership Group | Human Owner | 批准任务、模型、限制和最终发布 |

## 角色职责、输入、输出、工具、技能、知识和权限

| 角色 | 输入 | 输出 | 工具与技能 | 知识来源 | 权限 |
|---|---|---|---|---|---|
| Orchestrator / Controller | 客户请求、输入文件路径、预算与状态 | 阶段调度、重试/停止决定、检查点、最终状态 | `src/northstar/workflow.py`、`src/northstar/state.py`、`earnings-brief` skill | 项目任务契约、`AGENTS.md`、已保存证据 | 推进/回退阶段、写入状态和审计记录；不能修改原始数据或绕过审批 |
| Human Owner | 公司/客户/产品定义、任务契约、审批请求 | Provider 选择、范围批准、最终发布决定 | 浏览器工作台、`src/approve_run.py` | 领域判断、客户需求、风险边界 | 批准/拒绝发布、采纳/回滚 Evo；不是自动 Agent |
| Evidence Agent | CSV 或 PDF、元数据、任务契约 | 规范化行、来源 ID、提取日志、证据包 | Python CSV、`pdfplumber`、来源校验 | 原始文件、元数据、项目 Skills | 只读输入，写入 `evidence.json` 和检查记录；不能计算结论 |
| Analysis Agent | 已通过 Gate 的证据包 | CAGR、增长、利润率、FCF、杠杆、EPS、转换率 | `src/northstar/checks.py`、Python 算术 | 已检查证据、公式规范 | 只计算已定义指标，写指标工件；不能引入外部市场数据 |
| Report Agent | 指标、证据包、Critic 修复意见 | 六段有引用的报告 JSON | DeepSeek API、Replay Provider 或离线模板、`report_agent.md` | 已检查证据、任务契约、产品范围 | 只能写叙事；不能修改原始指标或自行批准 |
| Critic Agent | 完整草稿、证据、指标 | 结构化 findings、严重级别、pass/repair verdict | DeepSeek API、Replay Provider、数值容差检查、`critic_agent.md` | 审核规则、证据与确定性计算 | 可阻塞交付、退回草稿；不能改写原报告或绕过 Python 错误 |
| Renderer Agent | 已接受的草稿、证据、指标、审计记录 | HTML、PDF、PNG 图表、批准版本 | ReportLab、Pillow、`reporting.py` | 模板、已检查数据、品牌/版式规则 | 只写 `output/runs/<run-id>/`；不能更改事实 |
| Verification Gate | 输出文件、Manifest、Critic verdict、Approval artifact | 检查结果和 `delivery-manifest.json` | Python、Hash、PDF header 检查 | 验收标准 | 可阻止交付；不能自动创建 Human Owner 批准 |

## 从客户请求到产品验收的依赖与交接

| 顺序 | 上游输入/依赖 | 当前动作 | 下游交接 |
|---|---|---|---|
| 1 | 客户任务、限制、源文件 | Orchestrator 建立任务契约、run ID 和状态 | 通过 `input_hash` 和运行请求交给 Evidence Agent |
| 2 | 原始证据 | Evidence Agent 提取表格、写入来源 ID、记录 PDF 页/表/行 | `evidence.json` 交给 Python Gate |
| 3 | 证据包 | Gate 检查字段、期间、来源、正负关系和会计身份 | 通过后才交给 Analysis Agent；失败即阻断 |
| 4 | 已检查证据 | Analysis Agent 复算指标和变化 | `metrics.json` 交给 Report Agent 与 Critic 上下文 |
| 5 | 指标、证据、Critic 历史 | Report Agent 生成六段草稿 | 草稿 JSON 交给 Critic Agent，不覆盖原证据 |
| 6 | 草稿、证据、指标 | Critic 检查并返回 findings | `pass` 进入渲染；`repair` 生成 repair packet 回退 Report Agent，最多两轮 |
| 7 | 已接受草稿与检查结果 | Renderer 生成 HTML/PDF/图表 | 工件和审计记录交给 Verification Gate |
| 8 | 工件 | Gate 验证文件、Hash、PDF 头和 Critic | Manifest 状态置为 `awaiting_approval` |
| 9 | 待批准工件 | Human Owner 审阅并批准/拒绝 | 批准后重新渲染带 release badge 的 HTML/PDF 和 `approval.json` |
| 10 | 批准记录 | Orchestrator 写入 `delivered` | 只有此时正式链接解锁；可继续接收 Evo 反馈 |

## Agent 决策与 Harness/控制器执行规则

### Agent 可决定

- Report Agent 在已检查指标和证据范围内组织语言、解释趋势、选择段落结构。
- Critic Agent 根据引用、数值、限制和语气提出独立 findings。
- 在安全调用范围外，模型可选择是否使用外部 Provider；但失败必须留下状态并回退。

### Harness 强制决定

- 数据列、期间顺序、来源 ID、正负关系、会计关系和数值容差由 Python 判断。
- 阶段顺序、最大修复轮数、重试上限、状态转换和 Hash 校验由 Controller 执行。
- Critic 有 critical finding 时不能渲染和交付。
- 未出现 `approval.json` 时，状态只能停在 `awaiting_approval`。
- 中断恢复前必须验证已完成工件的 Hash；验证失败时使失效检查点失效。
- Evo 候选必须通过固定测试并得到 Human Owner 采纳，不能自动改写系统。

## 确定性计算代码

`src/northstar/checks.py` 是主要计算模块：

- `load_evidence`：读取 CSV/PDF 后验证输入；
- `validate_evidence`：检查必需列、数值、期间、来源和会计关系；
- `calculate_metrics`：计算收入增长、CAGR、毛利率、营业利润率、净利率、FCF、FCF margin、净债务、净债务/FCF、稀释 EPS、FCF 转换率、现金转换率和 EPS 增长；
- `sha256_file`：记录输入和工件哈希。

`src/northstar/state.py` 负责状态持久化、工件 Hash、恢复校验和不可变审批记录。模型输出永远不能替代这些代码。

## 创始人和 Human Owner 保留的权限

- 定义公司、客户、产品和本次研究任务。
- 决定是否允许真实模型 Provider，并配置自己的 Key。
- 决定证据范围和不可绕过的禁止事项。
- 查看 Critic findings、限制和源代码后批准或拒绝发布。
- 决定是否采纳 Evo 候选；未批准时保留旧版本。
- 决定最终研究结果是否用于真实业务；系统没有交易或授信执行权限。

## 一次完整交接例

1. Human Owner 设定“仅使用提供的财务证据，不抓取市场数据，不给出投资建议”。
2. Orchestrator 创建 run，并调用 Evidence Agent 读取 `data/raw/sample_aurora.csv`。
3. Evidence Agent 返回 4 个期间和每行 Source ID；Gate 检查通过。
4. Analysis Agent 计算 FY2025 收入 1,510.0、增长率 14.4%、营业利润率 20.2%、FCF 235.0、净债务 -370.0 和 EPS 2.14。
5. Report Agent 调用模型生成六段报告；模型不能改变指标。
6. Critic Agent 独立调用模型和数值容差检查，返回 `pass`。
7. Renderer 生成 3 页 PDF；Verification Gate 检查 `%PDF-`、图表、Hash 和 Critic。
8. 状态停止在 `awaiting_approval`。
9. Human Owner 批准，系统写入 `approval.json`，状态变为 `delivered`。
10. 若未来出现错误，Evo 反馈先生成候选，经过固定测试和人工采纳后才生效。

## 代码与证据索引

- 调度与恢复：`src/northstar/workflow.py`
- 状态与检查点：`src/northstar/state.py`
- 角色实现：`src/northstar/agents.py`
- 模型 Provider：`src/northstar/provider.py`
- 确定性计算：`src/northstar/checks.py`
- PDF 证据抽取：`src/northstar/pdf_extraction.py`
- 渲染：`src/northstar/reporting.py`
- 审批：`src/approve_run.py`
- Evo：`src/northstar/evolution.py`、`src/propose_evolution.py`
- 机器可读证据：`output/runs/*/audit/`、`delivery-manifest.json`、`.state/runs/*/state.json`
