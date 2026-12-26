import os, hmac
import streamlit as st
from dotenv import load_dotenv
load_dotenv()
from database import init, connect, rows, today
from agent import Agent
from tools import staff_update_order_status, Tools

st.set_page_config(page_title='SmartServe AI',page_icon='◈',layout='wide')
init()
st.markdown('''<style>
.stApp {background:#10141e;color:#edf2f7;} [data-testid="stSidebar"] {background:#171d2b;} h1,h2,h3 {color:#e8c77b !important;} [data-testid="stChatMessage"] {border:1px solid #333e50;border-radius:14px;padding:12px;} [data-testid="stChatMessageContent"] p {direction:rtl;text-align:right;} .hero {background:linear-gradient(120deg,#202c42,#332b1d);padding:26px;border:1px solid #6e5b35;border-radius:18px;margin-bottom:18px;} .hero h1 {margin:0;font-size:2.4rem;} .hero p {color:#e5e7eb;margin:8px 0 0;}
</style><div class="hero"><h1>◈ SmartServe AI</h1><p>AI Customer Service Agent · خدمة العملاء الذكية</p></div>''',unsafe_allow_html=True)

def secret(name,default=''):
    value=os.getenv(name)
    if value: return value
    try: return st.secrets.get(name,default)
    except Exception: return default
with st.sidebar:
    st.header('إعدادات التشغيل')
    key=secret('GEMINI_API_KEY') or st.text_input('Gemini API key',type='password',help='لا تحفظ المفتاح في GitHub.')
    model=st.text_input('Gemini model',value=secret('GEMINI_MODEL','gemini-3.8-flash'))
    st.caption('بيئة عرض ببيانات وهمية فقط. اختيار الحساب محاكاة للهوية وليس مصادقة حقيقية.')
    selection=st.selectbox('الحساب التجريبي',['عميل 1 — 0791234567']+[f'عميل {i}' for i in range(2,11)]+['ضيف / حساب جديد'])
    customer=None if selection.startswith('ضيف') else int(selection.split()[1])
    reset=st.button('محادثة جديدة',use_container_width=True)
    showlogs=st.checkbox('عرض Tool Calling',value=True)
    st.caption('قاعدة SQLite محلية • توقيت الأردن')
identity=(selection,model,key)
if reset or st.session_state.get('identity')!=identity:
    st.session_state.identity=identity; st.session_state.messages=[]; st.session_state.agent=None
if key and st.session_state.agent is None:
    try: st.session_state.agent=Agent(key,model,customer)
    except Exception as e: st.error('تعذر تهيئة Gemini: '+type(e).__name__)
a=st.session_state.agent
active_id=a.tools.customer_id if a else customer
chat,records=st.tabs(['المحادثة الذكية','سجل حسابي'])
with chat:
    left,right=st.columns([3,2])
    with left:
        st.subheader('كيف نقدر نساعدك؟')
        st.caption('حجز وتعديل المواعيد • أسعار الخدمات • متابعة الطلبات • الدعم')
        with st.chat_message('assistant'): st.write('أهلاً! أنا SmartServe، كيف بقدر أساعدك اليوم؟')
        for msg in st.session_state.messages:
            with st.chat_message(msg['role']): st.write(msg['content'])
        def send(message,approved=False):
            st.session_state.messages.append({'role':'user','content':message})
            try:
                with st.spinner('جارٍ معالجة الطلب...'):
                    answer=a.reply(message,approved_event=approved)
            except Exception as e:
                # Do not replay uncertain side effects. Reset API conversation only; retain tool/DB records.
                a.history=[]; a.tools.approved=None
                answer='تعذر الاتصال بالنموذج ('+type(e).__name__+'). تحقق من المفتاح واسم النموذج والحصة. راجع سجل حسابك والأدوات قبل إعادة أي عملية.'
                print('Model error:',type(e).__name__,flush=True)
            st.session_state.messages.append({'role':'assistant','content':answer})
        if not a: st.warning('أدخل Gemini API key من الشريط الجانبي لتشغيل المحادثة الحقيقية.')
        if a and a.tools.pending:
            p=a.tools.pending; st.warning('عملية تنتظر تأكيدك — لم تُنفذ بعد')
            st.json(p)
            c1,c2=st.columns(2)
            if c1.button('تأكيد العملية',type='primary',use_container_width=True):
                a.tools.approve(); send('حدث تأكيد من واجهة المستخدم: أؤكد العملية المحددة '+str(p),approved=True); st.rerun()
            if c2.button('رفض العملية',use_container_width=True):
                a.tools.deny(); send('رفضت العملية المعلقة، لا تنفذها.'); st.rerun()
        prompt=st.chat_input('اكتب طلبك بالعربية أو الإنجليزية...',disabled=not bool(a))
        if prompt and a: send(prompt); st.rerun()
    with right:
        st.subheader('Tool Activity')
        if showlogs and a:
            for item in reversed(a.tools.logs[-30:]):
                with st.expander(('✓ ' if item['result'].get('ok') else '⚠ ')+item['tool']): st.json(item)
        else: st.caption('سيظهر سجل استدعاءات الأدوات عند تشغيل الوكيل.')
        st.divider(); st.markdown('**جرّب مثالاً:**')
        for q in ['قديش سعر تصميم تطبيق موبايل؟','بدي أحجز موعد','وين وصل الطلب 1024؟','بدي أحكي مع موظف حقيقي']:
            if st.button(q,disabled=not bool(a),use_container_width=True): send(q); st.rerun()
with records:
    if active_id:
        with connect() as c:
            for title,table in [('مواعيدي','appointments'),('طلباتي','orders'),('الإشعارات داخل التطبيق','notifications'),('الشكاوى','tickets'),('طلبات التواصل مع موظف','handoffs')]:
                st.subheader(title); data=rows(c.execute(f'SELECT * FROM {table} WHERE customer_id=? ORDER BY id DESC',(active_id,)))
                if data: st.dataframe(data,use_container_width=True,hide_index=True)
                else: st.caption('لا توجد سجلات.')
    else: st.info('اختر حساباً تجريبياً أو أنشئ حساباً جديداً في المحادثة.')
admin_password=secret('ADMIN_PASSWORD')
if admin_password:
    with st.expander('لوحة الموظف — محمية بكلمة مرور'):
        supplied=st.text_input('كلمة مرور الموظف',type='password')
        if supplied and hmac.compare_digest(supplied,admin_password):
            order=st.number_input('رقم الطلب',min_value=1,value=1024,step=1)
            status=st.selectbox('الحالة الجديدة',['Pending','In progress','Completed','Cancelled'])
            if st.button('تحديث حالة الطلب'):
                result=staff_update_order_status(order,status,is_staff=True); st.json(result); print('Staff update:',result,flush=True)
            with connect() as c:
                st.write('قائمة طلبات التواصل التجريبية'); st.dataframe(rows(c.execute('SELECT * FROM handoffs')),hide_index=True)
