"""Pure presentation helpers. No data reads, writes, permissions or session state."""
from html import escape
import re

# Exact presentation aliases only. Composite/ambiguous pallet names stay unknown.
PALLET_COLOURS = {
    'standard': {'background': '#FFFFFF', 'text': '#1D1D1F', 'border': '#86868B'},
    'plastic': {'background': '#111111', 'text': '#FFFFFF', 'border': '#111111'},
    'chep': {'background': '#155CB4', 'text': '#FFFFFF', 'border': '#155CB4'},
    'loscam': {'background': '#C62828', 'text': '#FFFFFF', 'border': '#C62828'},
    'unknown': {'background': '#62626A', 'text': '#FFFFFF', 'border': '#62626A'},
}
PALLET_ALIASES = {
    'normal': 'standard', 'standard': 'standard',
    'pp pallet': 'standard', 'sprayed std pallet': 'standard',
    'std wooden plain pallet': 'standard', 'standard plain pallet': 'standard',
    'plastic': 'plastic', 'plastic pallet': 'plastic', 'chep': 'chep', 'loscam': 'loscam',
}
UI_THEME_TOKENS = {
    'background': '#F5F5F7', 'card': '#FFFFFF', 'text': '#1D1D1F',
    'secondary': '#51515A', 'blue': '#0066D6', 'line': '#D2D2D7',
    'warning': '#B45309', 'danger': '#C62828',
}
MACHINE_STATUS_COLOURS = {
    'running': '#147D3F', 'stopped': '#B45309', 'no_plan': '#62626A',
    'changeover': '#7439B8', 'next': '#155CB4', 'completed': '#147D3F',
    'unknown': '#62626A',
}
STATUS_ALIASES = {
    'running':'running', 'paused':'stopped', 'stopped':'stopped', 'idle':'stopped',
    'maintenance':'stopped', 'next':'next', 'queued':'next', 'planned':'next',
    'no plan':'no_plan', 'setup':'changeover', 'changeover':'changeover',
    'completed':'completed', 'finished':'completed',
}


def render_pallet_badge(pallet_type, t=None):
    raw = str(pallet_type or '').strip()
    label = t('optim.pallet_badge') if t else 'PALLET'
    name = raw or (t('optim.not_specified') if t else 'Not specified')
    category = PALLET_ALIASES.get(raw.casefold(), 'unknown')
    style = PALLET_COLOURS[category]
    # Class rules carry !important: Streamlit's HTML-to-React conversion rejects inline !important.
    fixed = (f'background:{style["background"]};color:{style["text"]};'
             f'-webkit-text-fill-color:{style["text"]};border-color:{style["border"]};'
             'color-scheme:only light;forced-color-adjust:none')
    return f'<span class="mis-pallet mis-pallet-{category}" style="{fixed}">{escape(label)}: {escape(name)}</span>'


def status_colour(status):
    return MACHINE_STATUS_COLOURS[STATUS_ALIASES.get(str(status or 'No Plan').strip().casefold(), 'unknown')]


FIELDS = {
    'product': ('ProductName', 'product_name', 'running_product'),
    'status': ('Status', 'status'), 'planned': ('PlannedQty', 'planned_qty'),
    'completed': ('CompletedQty', 'completed_qty'), 'notes': ('Notes', 'notes'),
    'material': ('Material', 'material'), 'colour': ('ColourMasterbatch', 'colour_masterbatch'),
    'packaging': ('PackagingType', 'packaging_type', 'PackagingUnit', 'packaging_unit'),
    'option': ('PackagingOption', 'packaging_option'), 'pallet': ('PalletQty', 'pallet_qty'),
    'qc': ('QCNotes', 'qc_notes'), 'qc_required': ('QCRequired', 'qc_required'),
    'instructions': ('AdditionalInstructions', 'additional_instructions'),
    'code': ('ProductCode', 'product_code'), 'mould': ('MouldNumber', 'mould_number'),
    'weight': ('UnitWeightG', 'unit_weight_g'), 'material_weight': ('MaterialWeightG', 'material_weight_g'),
    'masterbatch_weight': ('MasterbatchWeightG', 'masterbatch_weight_g'),
    'second_weight': ('SecondMaterialWeightG', 'second_material_weight_g'),
    'operator': ('Operator', 'operator', 'OperatorName', 'operator_name'),
    'updated': ('LastUpdated', 'updated_at'), 'label': ('Label', 'label'),
    'bag': ('PalletBag', 'pallet_bag'), 'wrap': ('WrapPallet', 'wrap_pallet'),
    'pallet_type': ('PalletType', 'pallet_type'), 'stack': ('CartonUnitStackQty', 'carton_unit_stack_qty'),
    'additional': ('AdditionalPackaging', 'additional_packaging'),
    'food': ('FoodApplication', 'food_application'), 'corner': ('CornerProtector', 'corner_protector'),
    'location': ('InventoryLocationID', 'inventory_location_id'),
}
NOTE_ALIASES = {
    'packaging type':'packaging','packaging unit':'packaging','packaging option':'option',
    'pallet qty':'pallet','palletqty':'pallet','pallet bag':'bag','pallet type':'pallet_type',
    'wrap pallet':'wrap','wrap':'wrap','carton/unit/stack':'stack','stack':'stack',
    'carton qty / unit / stack':'stack','additional packaging':'additional',
    'label':'label','food application':'food','corner protector':'corner',
    'qc details':'qc','qc notes':'qc','instructions':'instructions',
}

def value(record, name):
    for key in FIELDS[name]:
        v=str(record.get(key, '') or '').strip()
        if v and v.casefold() not in {'nan','none'}:return v
    return ''

def number(v):
    try:return max(int(float(v or 0)),0)
    except (ValueError,TypeError):return 0

def notes_data(record):
    """Suppress only recognized, actually represented notes; preserve all free text."""
    fields={key:value(record,key) for key in FIELDS};free=[]
    for part in re.split(r'\s*\|\s*|\n',fields['notes']):
        part=part.strip()
        if not part:continue
        key,separator,text=part.partition(':')
        field=NOTE_ALIASES.get(key.strip().casefold()) if separator else None
        if field:
            if not fields[field]:fields[field]=text.strip();continue
            if fields[field].casefold()==text.strip().casefold():continue
        free.append(part)
    return fields,free

def badge(status,t):
    status=status or 'No Plan';key=status.strip().casefold()
    label={'running':'running','next':'next','queued':'next','planned':'planned','paused':'paused','stopped':'stopped','idle':'idle','completed':'completed','finished':'completed','no plan':'no_plan'}.get(key)
    text=t('optim.'+label) if label else status
    return f'<span class="mis-badge mis-state-{STATUS_ALIASES.get(key, "unknown")}" style="background:{status_colour(status)};color:#FFFFFF;-webkit-text-fill-color:#FFFFFF">{escape(text)}</span>'


def progress_html(record,t,*,show_remaining=True):
    planned=number(value(record,'planned'));completed=number(value(record,'completed'))
    percent=min(completed/planned*100,100) if planned else 0
    colour=status_colour(value(record,'status'))
    remaining=(f'<span class="mis-remaining">{escape(t("optim.remaining"))} <b>{max(planned-completed,0):,}</b></span>' if show_remaining else '')
    return (f'<div class="mis-progress-copy"><span>{escape(t("optim.completed"))} <b>{completed:,} / {planned:,}</b></span>'
            +remaining+'</div>'
            f'<div class="mis-progress" role="progressbar" aria-label="{escape(t("optim.completed"))}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{percent:.1f}"><span style="width:{percent:.1f}%;background:{colour}"></span></div>')

def pair(label,v):
    if not str(v or '').strip():return ''
    return f'<div class="mis-pair"><dt>{escape(label)}</dt><dd>{escape(str(v))}</dd></div>'

def display_label(label):
    prefix = r'^IM LABEL\s*-\s*CROM\s+4L\s+BUCKET\s+(?=\S)'
    return re.sub(prefix, '', label, count=1, flags=re.IGNORECASE)


def details_html(record,t,*,technical_html='',notice_html='',published_at=None,
                 worker_sync_state='unavailable'):
    f,free=notes_data(record)
    f['label'] = display_label(f['label'])
    publication = ''
    if published_at is not None:
        f['updated'] = ''
        state = worker_sync_state if worker_sync_state in ('normal', 'sync_error', 'interrupted') else 'unavailable'
        status = pair(t('optim.worker_sync'), t('optim.sync_'+state))
        if state in ('sync_error', 'interrupted'):
            status = f'<div class="mis-sync-warning" role="alert">{status}</div>'
        publication = (
            '<dl class="mis-publication">'
            + pair(t('optim.last_published'), published_at)
            + status
            + '</dl>'
        )
    primary=''.join(pair(t('optim.'+k),f[k]) for k in ['material','colour','packaging','option','pallet','stack','bag','wrap','additional','label','food','corner','location'])
    primary+=f'<div class="mis-pair"><dt>{escape(t("optim.pallet_type"))}</dt><dd>{render_pallet_badge(f["pallet_type"],t)}</dd></div>'
    important=''.join(pair(t('optim.'+k),f[k]) for k in ['qc_required','qc','instructions'])
    extra=''
    if free:
        text=' | '.join(free)
        if re.search(r'QC|urgent|warning|special|do not|must|重要|注意|异常|特例|禁止',text,re.I):
            important+=pair(t('optim.notes'),text)
        else:extra=f'<details class="mis-details"><summary>{escape(t("optim.notes"))}</summary><p>{escape(text)}</p></details>'
    tech=''.join(pair(t('optim.'+k),f[k]) for k in ['code','mould','material_weight','second_weight','masterbatch_weight','weight','operator','updated'])
    tech += technical_html
    return (f'<section class="mis-card" style="--mis-status:{status_colour(f["status"])}"><div class="mis-header">'+badge(f['status'],t)+'</div>'
            f'<h2 class="mis-product">{escape(f["product"] or t("optim.no_plan"))}</h2>'
            +progress_html(record,t)+publication+f'<dl class="mis-facts">{primary}</dl>'
            +(f'<div class="mis-important"><h3>{escape(t("optim.important"))}</h3><dl>{important}</dl></div>' if important else '')
            +notice_html+extra+(f'<details class="mis-details"><summary>{escape(t("optim.technical"))}</summary><dl>{tech}</dl></details>' if tech else '')+'</section>')

def queue_html(record,t):
    label=value(record,'product') or value(record,'code')
    fields,_=notes_data(record)
    body=badge(value(record,'status'),t)+render_pallet_badge(fields['pallet_type'],t)+f'<span>{escape(label)}</span><small>{number(value(record,"planned")):,}</small>'
    return f'<span class="mis-queue">{body}</span>'

CSS='''
:root { --mis-bg:#F5F5F7; --mis-card:#FFFFFF; --mis-text:#1D1D1F; --mis-secondary:#6E6E73; --mis-blue:#007AFF; --mis-line:#E5E5EA; color-scheme:only light; }
.mis-card { display:block; background:var(--mis-card); color:var(--mis-text); border:1px solid var(--mis-line); border-left:5px solid var(--mis-status,var(--mis-line)); border-radius:18px; padding:20px; margin:12px 0; box-shadow:0 2px 10px #00000004; text-decoration:none; min-width:0; }
.mis-header { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }
.mis-product { font-size:1.25rem; line-height:1.4; font-weight:650; margin:14px 0; overflow-wrap:anywhere; }
.mis-badge { display:inline-block; border-radius:20px; padding:4px 10px; font-size:.8rem; font-weight:600; background:#EFEFF4; color:#6E6E73; white-space:nowrap; }

.mis-progress-copy { display:flex; justify-content:space-between; gap:12px; flex-wrap:wrap; font-size:.9rem; color:var(--mis-secondary); }
.mis-progress-copy b { color:var(--mis-text); }.mis-progress { height:8px; border-radius:8px; background:#EFEFF4; margin:12px 0 18px; overflow:hidden; }.mis-progress>span { display:block; height:100%; background:var(--mis-blue); }
.mis-pair { display:grid; grid-template-columns:minmax(105px,1fr) minmax(0,2fr); gap:10px; margin:10px 0; font-size:.92rem; }.mis-pair dt { color:var(--mis-secondary); }.mis-pair dd { margin:0; overflow-wrap:anywhere; white-space:pre-wrap; }
.mis-details { padding-top:12px; margin-top:14px; border-top:1px solid var(--mis-line); }.mis-details summary { min-height:44px; cursor:pointer; color:var(--mis-blue); display:flex; align-items:center; }.mis-details p { white-space:pre-wrap; overflow-wrap:anywhere; }
.mis-important { background:#FFF7E9; border-left:5px solid #B45309; border-radius:10px; padding:12px; margin:16px 0; }.mis-important h3 { margin:0; font-size:1rem; }
.mis-queue { display:flex; flex-wrap:wrap; align-items:center; gap:12px; padding:12px; min-height:48px; border-bottom:1px solid var(--mis-line); color:var(--mis-text); text-decoration:none; }.mis-queue > span:not(.mis-badge):not(.mis-pallet) { flex:1; overflow-wrap:anywhere; }.mis-queue small { color:var(--mis-secondary); }
@media(max-width:440px) { .mis-card { padding:16px; border-radius:16px; }.mis-progress-copy { font-size:.84rem; }.mis-pair { grid-template-columns:minmax(90px,1fr) minmax(0,1.7fr); } }
'''

CSS += """
.mis-pallet { display:inline-block; max-width:100%; box-sizing:border-box; border:1px solid; border-radius:9px; padding:7px 11px; font-size:.82rem; font-weight:700; line-height:1.35; white-space:normal; overflow-wrap:anywhere; vertical-align:middle; }
.mis-remaining b { font-size:1.15rem; font-weight:750; }
.mis-badge { padding:6px 11px; color-scheme:only light; }
.mis-important { color:#1D1D1F; }
.mis-important h3 { color:#9A3412; }
"""
CSS += ':root {' + ''.join('--mis-' + css + ':' + UI_THEME_TOKENS[key] + ';' for css,key in [('bg','background'),('card','card'),('text','text'),('secondary','secondary'),('blue','blue'),('line','line')]) + '}'


CSS += """
.mis-card .mis-product, .stApp a.mis-card .mis-header, .stApp a.mis-card .mis-progress-copy { color:var(--mis-text); text-decoration:none; }
.stApp .production-alert-note { background:#FFF3E0; color:#7C2D12; border:1px solid #B45309; border-left:5px solid #B45309; border-radius:12px; padding:14px; margin:12px 0; }
.stApp .production-alert-note .alert-title { font-weight:750; }
.stApp a.mis-card-link, a.mis-card-link {display:block;color:var(--mis-text)!important;text-decoration:none!important;}.mis-overview .mis-packaging {display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;} .mis-overview .mis-progress {margin-bottom:12px;}
.mis-card {max-width:100%;box-sizing:border-box;}
.mis-progress-copy {min-width:0;max-width:100%;justify-content:flex-start;column-gap:24px;row-gap:8px;}
.mis-progress-copy>span {max-width:100%;overflow-wrap:anywhere;}

* {box-sizing:border-box;}
body {margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",system-ui,sans-serif;background:var(--mis-bg);color:var(--mis-text);}
[hidden] {display:none!important;}
.preview-bar {min-height:60px;background:var(--mis-card);border-bottom:1px solid var(--mis-line);}
.preview-bar .wrap {min-height:60px;display:flex;align-items:center;justify-content:space-between;gap:12px;}
.brand {font-weight:750;font-size:1.08rem;}
.note {color:var(--mis-secondary);font-size:.78rem;white-space:nowrap;}
.machine-tabs {display:flex;gap:8px;margin-bottom:20px;}
.machine-tabs button {font:inherit;font-weight:650;min-height:44px;padding:8px 14px;border:1px solid var(--mis-line);border-radius:8px;background:white;color:var(--mis-text);cursor:pointer;}
.mis-card .mis-product {font-size:clamp(1.3rem,2.8vw,2rem);font-weight:670;margin:15px 0 19px;}
.mis-progress-copy {justify-content:flex-start;align-items:baseline;column-gap:24px;row-gap:6px;}
.mis-progress-copy .mis-remaining b {font-size:1.18em;}
.mis-facts {margin-block:0;}
.mis-sync-warning {background:#FFF7E9;color:#9A3412;border-radius:8px;padding:1px 6px;}.mis-sync-warning dt {color:inherit;}
.mis-publication {margin:0 0 12px;padding-bottom:8px;border-bottom:1px solid var(--mis-line);}
.mis-pair {grid-template-columns:minmax(120px,1fr) minmax(0,2fr);line-height:1.5;}
.mis-queue {display:grid;grid-template-columns:max-content max-content minmax(0,1fr) max-content;}
.mis-queue small {text-align:right;font-variant-numeric:tabular-nums;}
@media (max-width:520px) {
  .mis-card .mis-product {margin:12px 0 14px;}
  .mis-pair {grid-template-columns:minmax(94px, 0.95fr) minmax(0, 1.55fr);gap:8px;margin:8px 0;font-size:.86rem;}
  .mis-progress-copy {font-size:.83rem;column-gap:13px;}
  .mis-queue {grid-template-columns:max-content max-content minmax(0,1fr);grid-template-areas:"state pallet qty" "title title title";padding:9px 0;gap:6px 8px;}
  .mis-queue .mis-badge {grid-area:state;}
  .mis-queue .mis-pallet {grid-area:pallet;}
  .mis-queue > span:not(.mis-badge):not(.mis-pallet) {grid-area:title;}
  .mis-queue small {grid-area:qty;}
}

"""

EN = {
    'optim.running': 'Running',
    'optim.next': 'Next',
    'optim.planned': 'Planned',
    'optim.paused': 'Paused',
    'optim.stopped': 'Stopped',
    'optim.idle': 'Idle',
    'optim.completed': 'Completed',
    'optim.no_plan': 'No Plan',
    'optim.remaining': 'Remaining',
    'optim.material': 'Material',
    'optim.colour': 'Colour / Masterbatch',
    'optim.packaging': 'Packaging',
    'optim.option': 'Packaging option',
    'optim.pallet': 'Pallet quantity',
    'optim.stack': 'Carton / Stack quantity',
    'optim.pallet_type': 'Pallet type',
    'optim.bag': 'Pallet bag',
    'optim.wrap': 'Wrap pallet',
    'optim.additional': 'Additional packaging',
    'optim.label': 'Label',
    'optim.food': 'Food application',
    'optim.corner': 'Corner protector',
    'optim.location': 'Location',
    'optim.qc_required': 'QC required',
    'optim.qc': 'QC requirements',
    'optim.instructions': 'Production instructions',
    'optim.notes': 'Additional notes',
    'optim.technical': 'Technical information',
    'optim.important': 'QC / Important instructions',
    'optim.code': 'Product code',
    'optim.mould': 'Mould number',
    'optim.material_weight': 'Material weight (g)',
    'optim.second_weight': 'Second material weight (g)',
    'optim.masterbatch_weight': 'Masterbatch weight (g)',
    'optim.weight': 'Unit weight (g)',
    'optim.operator': 'Operator',
    'optim.updated': 'Data timestamp',
    'optim.last_published': 'Last data publication',
    'optim.worker_sync': 'Worker sync status',
    'optim.sync_unavailable': 'Live heartbeat unavailable on mobile',
    'optim.sync_normal': 'Normal',
    'optim.sync_interrupted': 'Heartbeat interrupted',
    'optim.sync_sync_error': 'Worker reported a sync error',
    'optim.queue': 'Production queue',
    'optim.pallet_badge': 'PALLET',
    'optim.not_specified': 'Not specified',
}

ZH = {
    'optim.running': '生产中',
    'optim.next': '下一单',
    'optim.planned': '计划中',
    'optim.paused': '已暂停',
    'optim.stopped': '已停止',
    'optim.idle': '空闲',
    'optim.completed': '已完成',
    'optim.no_plan': '无生产计划',
    'optim.remaining': '剩余',
    'optim.material': '原料',
    'optim.colour': '颜色／色母',
    'optim.packaging': '包装方式',
    'optim.option': '包装选项',
    'optim.pallet': '每托盘数量',
    'optim.stack': '每箱／每叠数量',
    'optim.pallet_type': '托盘类型',
    'optim.bag': '托盘袋',
    'optim.wrap': '缠绕膜',
    'optim.additional': '附加包装',
    'optim.label': '标签',
    'optim.food': '食品用途',
    'optim.corner': '护角',
    'optim.location': '位置',
    'optim.qc_required': '需要质检',
    'optim.qc': '质检要求',
    'optim.instructions': '生产说明',
    'optim.notes': '补充说明',
    'optim.technical': '技术资料',
    'optim.important': '质检／重要生产说明',
    'optim.code': '产品编码',
    'optim.mould': '模具编号',
    'optim.material_weight': '原料重量（克）',
    'optim.second_weight': '第二原料重量（克）',
    'optim.masterbatch_weight': '色母重量（克）',
    'optim.weight': '单件重量（克）',
    'optim.operator': '操作员',
    'optim.updated': '数据时间',
    'optim.last_published': '上次数据发布',
    'optim.worker_sync': 'Worker 同步状态',
    'optim.sync_unavailable': '手机端暂无实时心跳',
    'optim.sync_normal': '正常',
    'optim.sync_interrupted': '心跳已中断',
    'optim.sync_sync_error': 'Worker 同步报错',
    'optim.queue': '生产队列',
    'optim.pallet_badge': '托盘',
    'optim.not_specified': '未指定',
}

CSS += """
.mis-queue-item > summary { display:block; cursor:pointer; list-style:none; }
.mis-queue-item > summary::-webkit-details-marker { display:none; }
.mis-queue-heading { font-size:1rem; margin:16px 0 0; }
"""
