# Exam Cram Helper

Exam Cram Helper 把真题、作业、课件、课堂笔记和老师提醒整理成可复核、可直接背诵的考前材料。它面向时间有限的应试复习，但不会把“押题”包装成确定预测，也不会为了压缩篇幅丢掉来源和不确定性。

## 选哪个版本？

- **轻量版**。打开 [LITE.txt](LITE.txt)，全文粘贴到聊天框，接着发资料即可。无需安装。附件读取、图片识别和生成文件取决于当前 AI 工具。
- **完整版**。资料很多、扫描件较多，或要中断后继续时，使用下方 2.6.1 Beta 的本地流程。需要能读写文件、执行 Python 的助手。后续脚本说明仅适用于完整版。

[下载完整版 ZIP](https://github.com/Ruanruan5312/exam-cram-helper/releases/download/v2.6.1-beta/exam-cram-helper-2.6.1-beta.zip) · [查看纯文本提示词](https://raw.githubusercontent.com/Ruanruan5312/exam-cram-helper/main/LITE.txt)

手写笔记可以先试一张。长录音或图片识别效果不佳时，可自己用豆包转文字，带图号或时间段贴回。助手会给提示词。完整版不自带离线语音模型。只处理有权分享的资料，先遮去姓名、学号等信息。

## 它解决什么问题

旧式做法常把所有资料重新总结一遍，得到一份仍然很长、无法决定先背什么的文档；另一种做法则压缩过度，留下零散结论，却无法核对来源或适配题型。

本 Skill 先建立一次可复用的“证据账本”，再从同一账本派生：

1. 背诵版：按题型组织，答案写成容易踩点得分的结构。
2. 自测版：与背诵版使用相同题号，隐藏答案，便于查漏。
3. 知识框架图：交互 HTML、打印 PDF 或两种。
4. 临考速记版：优先级骨架、易错点和薄弱点。

## 直接开始 · 2.6.1 Beta

把整个 ZIP 交给能解压、执行 Python、读写文件的 AI 助手，并发一句：

> 请解压并按里面的 SKILL.md 带我开始考前复习，先告诉我资料放哪里。

助手从已有目录或附件识别科目，只问缺少的信息。① 白皮书首页含时间分配。生成前可多选②③④，选③时可指定格式。参见[简短选择题](references/choices.md)。放好文件后告诉助手一声。单独上传 ZIP 不一定会触发技能，网页聊天也不能凭路径读取电脑文件。

## 手写、板书和录音怎么处理？

- A 配置火山方舟 API，由助手调用豆包。需要相应模型权限，可能收费。
- B 让 Codex 直接操作你已登录的豆包。需要浏览器插件、Computer Use 或同等工具访问已登录会话及服务许可，未内置登录或浏览器驱动。
- C 自己使用豆包，助手提供[现成提示词](references/doubao.md)，可直接粘贴结果。
- D 不用豆包，使用本地提取工具。未选择时不向豆包发送资料。

可按文件混选。A 的请求流程做过离线模拟，A/B 未做真实账号联调。详见[识别方式与授权](references/doubao.md)。

## 给维护者的说明

解压后将含 SKILL.md 的 exam-cram-helper 文件夹放在用户目录的 .agents/skills/ 下，新开会话检查技能列表。也可直接在对话里指定 SKILL.md 的完整路径。旧版 Claude 的历史文件不参与运行。本版只在 Windows 的 Python 环境验证过，尚未验证 Claude 端的自动发现。

可以直接这样说：

> 请用 $exam-cram-helper 读取 D:/复习/课程A/资料，把工作进度放在 D:/复习/课程A/进度。明晚闭卷，剩 3 小时，目标 80 分。先看老师划的范围，再按题型出背诵和自测。没读到的页单列。

资料只需放到 Codex 能访问的本地文件夹。补资料后继续指定同一对目录。仅能上传附件时，先发范围与题型，然后按章追加。分片能限制单次读入长度，无法消除整门课的处理时间和模型用量。

### 运行环境

纯文本使用 Python 3.10+ 标准库。PDF、DOCX、PPTX 分别用 pypdf、python-docx、python-pptx。建议在技能目录以外创建虚拟环境，激活后从技能目录执行以下命令。没有依赖的格式会列入待核。

~~~powershell
python -m pip install -r requirements.txt -r ocr-requirements.txt
python -X utf8 scripts/batches.py scan "../demo-work" --root "tests/fixtures/materials"
python -X utf8 scripts/batches.py next "../demo-work"
python -X utf8 scripts/batches.py status "../demo-work"
python -X utf8 scripts/validate_pack.py tests/fixtures/sample-pack.md --manifest ../demo-work/manifest.json --self-test tests/fixtures/sample-self-test.md
python -X utf8 scripts/word_pack.py tests/fixtures/sample-pack.md tests/fixtures/sample-self-test.md ../demo-output --quick tests/fixtures/sample-last-minute.md
python -X utf8 scripts/framework.py tests/fixtures/framework.json ../demo-output --format both
python -X utf8 -m unittest discover -s tests
~~~

scan 建立清单并在本地保存分片。next 优先取文件名含考试范围、考纲等提示的片段。模型读完写入对应笔记后才推进。请看 [续读细节](references/batches.md)。旧脚本 build_source_manifest.py 仅适合一次性盘点，重建可能改变编号。请勿混用两套清单。

[背诵样例](tests/fixtures/sample-pack.md) · [自测样例](tests/fixtures/sample-self-test.md) · [临考样例](tests/fixtures/sample-last-minute.md)

### 限制与隐私

- 本地 RapidOCR 识别 PNG、JPEG、BMP、WebP 、PPTX 内嵌照片及文字稀少或图像占比较大的 PDF 页（包括带文字水印的扫描件）。可用 --no-ocr 关闭。手写、复杂版面、水印和内嵌图可能漏识或错识。音视频另行处理。含图表、公式、多栏排版的页面需对照原件。校验器只检查部分格式、来源编号和自测标题，无法判断答案是否正确。
- 每门课用独立目录，只放可信且有权处理的资料。跳过点号开头的路径、文件符号链接及 Office 锁文件。不要使用链接目录。文件损坏、无权限或超大文件可能导致提取失败或占用大量内存。
- 本地扫描、自测、排版脚本不联网传资料。A 和 B 会向豆包发送明确授权的材料。交给模型阅读的文本仍会进入模型上下文。工作目录含明文、已失效的旧分片和笔记，勿提交到公开仓库。移除原件不会自动清除缓存。

## 自测后继续练

想在手机或电脑上练习时，说“给我做离线自测卡”。打开 HTML，先复述，再核对答案，自评后可选“只练薄弱题”。页面只用浏览器本地存储。导出的 JSON 只有题目指纹和自评分，不含原答案。把它交给同一门课的助手，说“还剩 15 分钟，按这份记录帮我再过一次”。[助手操作说明](references/practice.md)

## 大批资料的遗漏检查

每片保留章节、定位、内容和题目去向。助手用 index 汇总章节，再用 audit 对照白皮书双向回查。旧版自由格式笔记需要核对后转换。进度目录的 coverage.md 记录文件状态，audit.md 记录需要回查的项目。即使没有结构缺口，也不能证明理解正确或没有遗漏。参见[操作细节](references/batches.md)。

## 版本与使用范围

当前为公开测试版，样例使用合成资料，尚未完成真实课程全面验证。供个人免费学习使用，未授权商业使用、转售或收费服务。
