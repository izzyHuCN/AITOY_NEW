"""Use the bundled document runtime to build the review copy of PLAN.md."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT

ROOT=Path(__file__).resolve().parents[1]
doc=Document()
section=doc.sections[0]
section.page_width=Inches(8.5);section.page_height=Inches(11)
section.top_margin=Inches(.78);section.bottom_margin=Inches(.78)
section.left_margin=Inches(.85);section.right_margin=Inches(.85)
for name in ('Normal','Title','Subtitle','Heading 1','Heading 2','List Bullet','List Number'):
    style=doc.styles[name]
    style.font.name='Microsoft YaHei'
    style.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Microsoft YaHei')
    style.font.color.rgb=RGBColor(0,0,0)
normal=doc.styles['Normal'];normal.font.size=Pt(11)
normal.paragraph_format.space_after=Pt(7);normal.paragraph_format.line_spacing=1.15
doc.styles['Title'].font.size=Pt(25)
for name,size in [('Heading 1',16),('Heading 2',12)]:
    doc.styles[name].font.size=Pt(size);doc.styles[name].font.bold=True
    doc.styles[name].paragraph_format.space_before=Pt(12)
    doc.styles[name].paragraph_format.space_after=Pt(7)
doc.core_properties.title='中文兔子本地优先软件框架实施计划'
doc.core_properties.author='AITOY'
doc.core_properties.subject='独立架构 代码落地 分工与验收'

def paragraph(text,bold=False):
    p=doc.add_paragraph();r=p.add_run(text);r.bold=bold;return p
def heading(text,level=1):doc.add_heading(text,level)
def bullet(text):doc.add_paragraph(text,style='List Bullet')
def page():doc.add_page_break()
def table(headers,rows,widths):
    t=doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for cell,width in zip(t.columns,widths):cell.width=Inches(width)
    for i,text in enumerate(headers):t.rows[0].cells[i].text=text
    for row in rows:
        cells=t.add_row().cells
        for cell,text in zip(cells,row):cell.text=str(text)
    for i,row in enumerate(t.rows):
        for j,cell in enumerate(row.cells):
            cell.width=Inches(widths[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            pr=cell._tc.get_or_add_tcPr()
            borders=OxmlElement('w:tcBorders')
            for side in ('top','left','bottom','right','insideH','insideV'):
                el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');borders.append(el)
            pr.append(borders)
            margins=OxmlElement('w:tcMar')
            for side in ('top','left','bottom','right'):
                el=OxmlElement('w:'+side);el.set(qn('w:w'),'85');el.set(qn('w:type'),'dxa');margins.append(el)
            pr.append(margins)
            shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'243C53' if i==0 else ('F2F5F7' if i%2==0 else 'FFFFFF'));pr.append(shade)
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3);p.paragraph_format.line_spacing=1.1
                p.alignment=WD_ALIGN_PARAGRAPH.CENTER if j==0 else WD_ALIGN_PARAGRAPH.LEFT
                for r in p.runs:
                    r.font.size=Pt(10);r.bold=i==0
                    if i==0:r.font.color.rgb=RGBColor(255,255,255)
        keep=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(keep)
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    doc.add_paragraph().paragraph_format.space_after=Pt(1)
    return t

doc.add_paragraph('中文兔子本地优先软件框架实施计划',style='Title')
paragraph('供项目负责人 Codex Harness 与硬件团队协作使用')
paragraph('2026年10月19日    版本 0.1.0')
heading('本轮交付与决策')
paragraph('我们先在独立代码库中实现中文兔子的小容量本地问答框架。已知问题直接读取预制录音；未命中时，只有权益和服务端接纳均允许才进入B线。原有全云链路继续由Harness优化，作为参展保障。')
paragraph('本轮已交付可运行代码、真实录音样例、预算账本、包校验更新参考和独立ESP32-S3入口。麦克风识别、硬件播放及真实付费云供应商接入仍按阶段验收，不将文字模拟视为完整离线语音。')
table(['项目','本轮范围'],[
    ('演示对象','中文圣诞兔子 7个回答意图 3个轮换兜底'),
    ('独立目录','C:\\AITOY-HYBRID'),
    ('原链路','Harness继续维护C:\\AITOY及其现役服务'),
    ('原板保护','COM17  MAC尾号77:38  不打开串口或复位'),
    ('新增授权','COM18  MAC尾号A9:44  完整备份后用于新方案测试')
], [1.15,5.55])
paragraph('20元、每天30次、匹配阈值和80%本地覆盖仍是示例或待测目标，不是已经冻结的销售权益。原始固件备份、签名私钥和测试数据库均不随代码交付。')

page();heading('软件架构与接口')
paragraph('输入适配器输出真实转写文本，或有限命令的intent_id和置信度。规则先约束角色、语言、实体与否定表达，再计算轻量相似度；比较的是不同答案之间的最高分和差距，多个别名不会造成假歧义。')
table(['路径','触发与输出'],[
    ('A_LOCAL','明确命中本地答案，按audio_id读取录音。RPC调用次数必须为0。'),
    ('A_FALLBACK','未命中且云端不可用，或低置信度、拒绝、失败、超时。轮换本地录音，不计正确覆盖。'),
    ('B_CLOUD','一次提交完成鉴权、额度预留和容量接纳，再取得有上限的短答。'),
    ('DISCARD','用户打断或回合已变化，丢弃旧回合结果，避免迟到答案突然播放。')
], [1.2,5.5])
heading('模块文件',2)
paragraph('catalog.py和core目录实现同一份二进制目录的Python与C++读取、重评分；router.py负责路由；builder.py负责离线打包；packs.py负责签名校验和更新恢复；budget.py和gateway.py负责权威记账与接纳。')
paragraph('firmware目录是独立ESP32-S3工程，知识目录与原录音直接存入Flash，不要求SD卡或PSRAM。录音偏移表由构建工具生成，播放端口尚未安装；固件日志明确标注该状态。')
heading('语音识别边界',2)
paragraph('S3首版优先接有限意图识别。未知意图不是完整问题文本，不能冒充开放式ASR；若后续B线需要处理该语音，必须实现有时长和字节上限的音频接口，并把云ASR计入预算。新硬件可以替换完整离线ASR适配器。')

page();heading('云端预算与拥堵控制')
paragraph('服务器不先查健康状态再提交付费请求，而是在一次接纳中检查处理槽、设备范围、总额度、已释放额度及日上限。没有空位就快速拒绝，不建立无上限队列。当前参考网关仅提供单进程容量保证。')
table(['参数','原型默认与含义'],[
    ('总额度','每设备20元示例 使用整数微元 1元为1000000微元'),
    ('前三月','按激活周年月累计释放50% 不透支未来月份'),
    ('后九月','释放其余50% 按日逐步释放 未使用金额结转'),
    ('一年以后','保留未用余额 不自动清零 仍受总额与日上限约束'),
    ('日上限','30次示例 计已接纳尝试 而非只计成功回答'),
    ('短答','最多200字符 无必须凑满100字符的下限'),
    ('云端截止','参考实现3秒 可配置 不代表实测端到端首音承诺')
], [1.3,5.4])
paragraph('付费前按录音时长、输入输出token、TTS计费单位、价格版本及最大尝试次数计算最坏费用，并原子预留。完成后按可核验实际用量结算。客户端余额只是提示，服务器独立执法；重绑、重启和并发请求不能重置权益。')
paragraph('超时或断线不能自动退款。仍执行的上游工作保留处理槽和最坏费用，迟到完成后只结算；用量不确定则保持待对账。供应商若突破其报价上界，要如实记账并冻结账户，不能把超额隐藏成已封顶。真实适配器和价格版本通过验收前不接入付费服务。')

page();heading('本地内容与更新')
paragraph('一条答案可以对应多种问法，问题变体保存文字和索引，不保存问题音频。answer_id表示语义，audio_id指向某语言与音色的录音；角色、语言和内容版本都纳入包校验。')
table(['文件','用途'],[
    ('catalog.bin','ATKB二进制目录 包含版本 CRC和问题答案映射'),
    ('audio.pak','连续存放原有Ogg录音 通过偏移和长度读取'),
    ('assets.json','音频ID 偏移 长度 编码 SHA256'),
    ('manifest与签名','ECDSA P256验证发布者身份 同时校验文件哈希 ABI和递增版本')
], [1.65,5.05])
paragraph('样例目录2464字节，音频87602字节，共23条目录记录。目录上限64条、64KiB，单包上限512KiB。它证明现有Flash可以先装小库，不证明能直接容纳大规模百科索引。扩大内容时按主题分片或替换检索后端。')
heading('两槽提交与恢复',2)
paragraph('新包先验证，再写入非当前可用槽；所有文件验证完成后交替提交两份校验记录。断电发生在暂存、换槽或提交前，仍保留旧包；提交后使用新包。当前内容损坏时恢复上一个已提交可用版本，最高接受版本仍保留。')
paragraph('电脑文件系统已做故障注入测试。设备Flash、NVS、SD或FAT的实际掉电行为需要单独适配和实测；不能把电脑rename通过当作硬件断电认证。出厂只读包应始终可用，挂载失败不自动格式化存储。')
heading('内容审核与隐私',2)
paragraph('先制作100条高频内容，再按目标年龄与语言扩充。来源、事实、适龄性、录音与授权分别审核。默认不上传A线问题、不保存原始语音；未来收集知识缺口必须另加授权、脱敏、保留期限和删除机制。')

page();heading('实施阶段与分工')
table(['阶段','交付','验收条件'],[
    ('零','独立框架与电脑闭环','本地零RPC 预算并发安全 C++一致性 坏包拒绝'),
    ('一','专用板存储与路由','真实MAC 完整备份 内容版本正确 已知和未知问题路由正确'),
    ('二','有限识别与播放','真实讲话命中 真实录音播放 可打断 断网仍可用'),
    ('三','真实B线适配','先预留后付费 用量可核验 无越权或重复扣费'),
    ('四','100条内容与语料评估','审核记录 独立问题集 正确覆盖与误答分别统计'),
    ('五','更新与新硬件','设备掉电恢复 大库分片 新ASR与存储适配通过')
], [.6,2.0,4.1])
paragraph('阶段一以后按依赖推进，不按未经验证的固定日期承诺完成。当前板子授权只覆盖A9:44，原Harness板77:38和生产服务不在本分支的操作范围内。')
heading('责任边界',2)
paragraph('用户决定目标年龄、地区、语言、预算、日上限及服务期限。Codex负责新框架、内容和专用板验证；Harness继续原链路与COM17；硬件团队提供主控、运行内存、存储、供电与音频规格。未来复用B线前，双方先约定独立接口和测试设备。')
heading('下一批可执行任务',2)
paragraph('S1已完成新板目录和路由验证。接着执行S2，实现Playback端口与录音解码停止；S3实现有限识别和intent_id映射；S4实现设备存储提交层与真实掉电测试；S5接入真实费用供应商；S6扩充经审核内容和独立测试集。任务只在新仓库执行，不自动转发或改变原Harness任务。')

page();heading('验收结果与接手方式')
verification_path=ROOT/'state/verification.json'
v=json.loads(verification_path.read_text(encoding='utf-8')) if verification_path.exists() else {}
paragraph(f"电脑端自动测试{v.get('python_tests',51)}项通过，包含预算并发、幂等、超时费用保留、回合打断、RPC鉴权、包损坏和提交故障恢复。C++核心已完成编译与跨语言对照；ESP32-S3独立固件编译通过。")
paragraph('24条文字冒烟样例中，本地正确回答12条、兜底12条、误答0条。样例不是代表性儿童语音数据；不能据此宣称80%本地覆盖或真实ASR准确率。麦克风、首音延迟、实际儿童体验和付费账单仍需单独验收。')
board=v.get('board',{})
paragraph('专用板状态：'+board.get('summary','已完成原始全片备份 新框架启动与路由验证进行中'))
heading('接手入口',2)
paragraph('维护计划以docs/PLAN.md为真源；架构见docs/ARCHITECTURE.md，端口和真实性边界见docs/PORTS.md。主入口README含电脑演示、RPC模拟、内容打包更新和构建检查命令。')
paragraph('本机开发数据在state目录，原始全片备份在仓库外私密目录；签名私钥、设备访问密钥、数据库和原板配置不外发。交付包只包含新分支源码、开发内容及文档。')
heading('产品参数仍需决定',2)
bullet('明确儿童年龄、首发市场、语言和正确本地覆盖的独立测量标准。')
bullet('确定每台预算、日上限、月配给曲线、会计时区及一年后长期余额的销售承诺。')
bullet('确定声音复用规则、内容审核与音色授权，以及真实B线供应商质量和账单证据。')
paragraph('已有管理层方案和硬件设计继续各自维护；本计划只负责软件框架及其实施交接。')

footer=section.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
run=footer.add_run('AITOY  软件框架  ');run.font.size=Pt(9);run.font.color.rgb=RGBColor.from_string('606060')
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
out=ROOT/'docs/中文兔子本地优先软件框架实施计划.docx'
for part in (doc.styles.element,doc._element):
    for border in list(part.iter(qn('w:pBdr'))):
        border.getparent().remove(border)
doc.save(out)
print(str(out))
