# Output contracts

All outputs derive from the same evidence ledger and retain stable item IDs.

## Study pack

Begin with a short decision page:

- confirmed exam facts versus assumptions;
- priority meanings;
- a study order matched to available time;
- unresolved questions that could change the plan.

默认交付可编辑的彩色 Word（.docx），先调用当前可用的文件生成工具。A4，深蓝分组标题，黑体题干，10.5–11 磅正文，红橙蓝灰四档文字标签，紫色小字出处，题干与首行答案同页。内部编号和英文标签不展示，只留数字题号。重新打开文件核对题号、颜色、分页和附件；无法检查就说明。不能生成 Word 时说明限制，优先给可打印的彩色 PDF，再退到可复制正文。勿把中间稿或改后缀的文件当 Word。

以下仅为程序读取的内部格式，关键词直接加粗，易错说明只在影响得分时保留。

```text
[Q-001] [Must] [名词解释] 花芽分化
来源：S01 当前范围；S03 第4章第12页
背诵答案：……
易错：……（仅在有证据或明确标为练习时）
```

Group primarily by actual question type when confirmed. If question types are unknown, group by suggested answer type and then topic without presenting them as the announced format.

## Self-test

Mirror the study pack item-for-item. Keep IDs, priority and question; hide the answer. Add a result field:

```text
[Q-001] 结果：不会 / 不完整 / 会但慢 / 熟练
遗漏关键词：________________
```

After a test round, update mastery state in the ledger. Do not regenerate mastered content at full length.

## Last-minute sheet

Build it from priority plus mastery, not merely by cutting the study pack to a fixed word count. Include:

- unmastered Must and High answer skeletons;
- exact numbers, formulas, sequences and contrast pairs;
- recent self-test errors;
- a short “do not confuse” list;
- no new unsupported content.

## Optional knowledge framework

Generate if selected. State one course-level organizing question, then attach topics through causal, temporal, spatial, hierarchical or compare/contrast relations. Do not make a decorative noun map.

## 按选择生成

先按 choices.md 确定选项。① 开篇含建议时间分配。中间稿用 UTF-8 Markdown，标题用 #，正文用普通段落，不使用表格。保留题号与出处。运行 python scripts/validate_pack.py PACK --manifest MANIFEST，选②才追加 --self-test TEST。检查答案和定位本身。通过后用 python scripts/word_pack.py PACK OUTPUT_DIR；选②时在 PACK 后插入 TEST；选④时末尾追加 --quick QUICK。使用新的成品目录。

除明确标记 [Defer] [范围外] 的项目，每题须有一行“背诵答案：实际内容”，多个得分点可续写在后续段落。来源格式为“来源：S001 第3页；S002 第2段”，不能只填编号。自测卷不应泄露答案。来源存在和正文非空不代表论断正确，逐题回查尤其是否定词、数值、考试范围。

选③时按 tests/fixtures/framework.json 的结构在进度目录写 outline.json。围绕一个课程主问题，每个分支说明因果、层次、比较或应用，每个分支的 relation 用 sequence 表示先后、cause 表示因果、parallel 表示并列，勿用箭头暗示虚假因果。steps 写完整的关系，source 保留题号与定位。运行 python scripts/framework.py outline.json OUTPUT_DIR --format html 或 pdf 或 both。HTML 用原生折叠控件，无外部资源。PDF 用 ReportLab 的中文字体，优先一页 A4，过密再按主题拆页，核对题号、页尾留白，确认有可读中文且无裁切，若阅读器缺字体则用可嵌入的本地字体或打印展开的 HTML。不要把源码当成图交付。
