import json, re
from datetime import date, datetime, timedelta
from database import connect, rows, one, today, TZ

def ok(**data): return {'ok':True,**data}
def error(message): return {'ok':False,'error':message}

def staff_update_order_status(order_id, status, *, is_staff=False):
    if not is_staff: return error('تحديث حالة الطلب للموظفين فقط.')
    if status not in ['Pending','In progress','Completed','Cancelled']: return error('حالة غير معتمدة')
    with connect() as c:
        n=c.execute('UPDATE orders SET status=? WHERE id=?',(status,order_id)).rowcount
        return ok(order_id=order_id,status=status) if n else error('رقم الطلب غير موجود')

class Tools:
    def __init__(self, customer_id=None):
        self.customer_id=customer_id; self.pending=None; self.approved=None; self.logs=[]
    def owner(self, customer_id):
        return self.customer_id is not None and customer_id==self.customer_id
    def call(self,name,args):
        try:
            if name not in SCHEMAS: result=error('أداة غير معروفة')
            else: result=getattr(self,name)(**args)
        except (ValueError, TypeError, KeyError): result=error('المدخلات غير صحيحة أو ناقصة')
        except Exception as exc:
            print('Tool error:',type(exc).__name__,flush=True); result=error('تعذر تنفيذ العملية. حاول مرة أخرى.')
        entry={'tool':name,'arguments':args,'result':result}; self.logs.append(entry)
        print(json.dumps(entry,ensure_ascii=False,default=str),flush=True); return result
    def approve(self):
        if self.pending: self.approved=self.pending.copy(); self.pending=None
    def deny(self): self.pending=None; self.approved=None
    def gate(self, name, args):
        item={'name':name,'args':args}
        if self.approved==item:
            self.approved=None; return None
        self.approved=None
        if self.pending and self.pending!=item: return error('يوجد إجراء آخر ينتظر التأكيد أو الرفض أولاً.')
        self.pending=item; return ok(confirmation_required=True,action=name,details=args,message='لم ينفذ الإجراء. اطلب من العميل ضغط تأكيد العملية في الواجهة.')
    def search_customer(self,phone='',email=''):
        if not self.customer_id: return error('اختر حسابك التجريبي من الواجهة أولاً.')
        if not phone and not email: return error('رقم الهاتف أو البريد مطلوب')
        with connect() as c:
            r=one(c.execute('SELECT id,name,phone,email FROM customers WHERE id=? AND ((phone=? AND ? != \'\') OR (email=? AND ? != \'\'))',(self.customer_id,phone,phone,email,email)))
            return ok(customer=r) if r else error('البيانات لا تطابق حسابك الحالي')
    def create_customer(self,name,phone,email):
        if self.customer_id: return error('أنت داخل حساب حالي بالفعل.')
        if not name.strip() or not re.fullmatch(r'\+?\d{8,15}',phone) or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email): return error('أدخل اسم وهاتف وبريد صحيح')
        try:
            with connect() as c:
                id=c.execute('INSERT INTO customers(name,phone,email) VALUES(?,?,?)',(name,phone,email)).lastrowid
            self.customer_id=id; return ok(customer_id=id)
        except Exception: return error('تعذر إنشاء الحساب؛ قد تكون البيانات مستخدمة مسبقاً.')
    def update_customer(self,customer_id,name='',phone='',email=''):
        if not self.owner(customer_id): return error('غير مصرح')
        fields={k:v for k,v in [('name',name),('phone',phone),('email',email)] if v}
        if not fields: return error('لا توجد حقول للتحديث')
        if phone and not re.fullmatch(r'\+?\d{8,15}',phone): return error('هاتف غير صالح')
        if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email): return error('بريد غير صالح')
        with connect() as c:
            c.execute('UPDATE customers SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',(*fields.values(),customer_id))
        return ok(customer_id=customer_id,updated=list(fields))
    def get_services(self,service_name=''):
        with connect() as c:
            items=rows(c.execute('SELECT * FROM services'))
        if service_name:
            aliases={'consultation':['استشارة','استشاره','consultation','استشارة تقنية'],'website':['موقع','تصميم موقع','ويب','website','web'],'mobile':['تطبيق','موبايل','تطبيق موبايل','تصميم تطبيق موبايل','mobile','app'],'design':['جرافيك','تصميم جرافيك','graphic','design'],'maintenance':['صيانة','صيانة تقنية','maintenance']}
            q=service_name.strip().lower(); items=[x for x in items if q==x['name'] or q==x['id'] or q in aliases.get(x['id'],[])]
        return ok(services=items,currency='JOD') if items else error('الخدمة غير متوفرة ضمن القائمة')
    def _slots(self,c,service_id,day):
        d=date.fromisoformat(day)
        if d<today() or d.weekday()==5: return []
        ts=rows(c.execute('SELECT time FROM slots WHERE day=? AND NOT EXISTS(SELECT 1 FROM appointments WHERE service_id=? AND datetime=slots.day||\'T\'||slots.time AND status=\'booked\') ORDER BY time',(day,service_id)))
        return [r['time'] for r in ts if datetime.fromisoformat(day+'T'+r['time']).replace(tzinfo=TZ)>datetime.now(TZ)]
    def get_available_slots(self,service_id,date):
        day=__import__('datetime').date.fromisoformat(date)
        with connect() as c:
            if not one(c.execute('SELECT id FROM services WHERE id=?',(service_id,))): return error('الخدمة غير متوفرة')
            slots=self._slots(c,service_id,date); alternatives=[]
            if not slots:
                for i in range(1,15):
                    d=str(day+timedelta(days=i)); t=self._slots(c,service_id,d)
                    if t: alternatives.append({'date':d,'times':t})
                    if len(alternatives)==2: break
            return ok(date=date,slots=slots,alternatives=alternatives)
    def _appointment(self,c,appointment_id):
        return one(c.execute("SELECT * FROM appointments WHERE id=? AND customer_id=? AND status='booked'",(appointment_id,self.customer_id)))
    def get_my_appointments(self):
        if not self.customer_id: return error('اختر حسابك التجريبي أولاً')
        with connect() as c: return ok(appointments=rows(c.execute('SELECT * FROM appointments WHERE customer_id=? ORDER BY datetime',(self.customer_id,))))
    def book_appointment(self,customer_id,service_id,datetime):
        if not self.owner(customer_id): return error('غير مصرح أو هوية العميل ناقصة')
        day,t=datetime.split('T'); args={'customer_id':customer_id,'service_id':service_id,'datetime':datetime}
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not one(c.execute('SELECT id FROM services WHERE id=?',(service_id,))): return error('خدمة غير موجودة')
            if t not in self._slots(c,service_id,day): return error('الموعد غير متاح؛ اطلب المواعيد البديلة')
            gate=self.gate('book_appointment',args)
            if gate: return gate
            id=c.execute('INSERT INTO appointments(customer_id,service_id,datetime) VALUES(?,?,?)',(customer_id,service_id,datetime)).lastrowid
        confirmation=self.call('send_confirmation',{'customer_id':customer_id,'appointment_id':id})
        return ok(appointment_id=id,datetime=datetime,notification=confirmation)
    def reschedule_appointment(self,appointment_id,new_datetime):
        day,t=new_datetime.split('T'); args={'appointment_id':appointment_id,'new_datetime':new_datetime}
        with connect() as c:
            c.execute('BEGIN IMMEDIATE'); a=self._appointment(c,appointment_id)
            if not a: return error('الموعد غير موجود ضمن حسابك')
            if t not in self._slots(c,a['service_id'],day): return error('الموعد الجديد غير متاح؛ اعرض بدائل')
            gate=self.gate('reschedule_appointment',args)
            if gate: return gate
            c.execute('UPDATE appointments SET datetime=? WHERE id=?',(new_datetime,appointment_id))
        confirmation=self.call('send_confirmation',{'customer_id':self.customer_id,'appointment_id':appointment_id})
        return ok(appointment_id=appointment_id,datetime=new_datetime,notification=confirmation)
    def cancel_appointment(self,appointment_id):
        with connect() as c:
            c.execute('BEGIN IMMEDIATE'); a=self._appointment(c,appointment_id)
            if not a: return error('الموعد غير موجود ضمن حسابك')
            gate=self.gate('cancel_appointment',{'appointment_id':appointment_id})
            if gate: return gate
            c.execute("UPDATE appointments SET status='cancelled' WHERE id=?",(appointment_id,))
        return ok(appointment_id=appointment_id,status='cancelled')
    def search_orders(self,order_id=0,customer_id=0):
        if not self.customer_id or (customer_id and not self.owner(customer_id)): return error('اختر حسابك أولاً؛ لا يمكن عرض طلبات الآخرين')
        with connect() as c:
            return ok(orders=rows(c.execute('SELECT * FROM orders WHERE customer_id=? AND (?=0 OR id=?)',(self.customer_id,order_id,order_id))))
    def get_order_status(self,order_id):
        r=self.search_orders(order_id=order_id)
        return ok(order=r['orders'][0]) if r.get('orders') else error('رقم الطلب غير موجود ضمن حسابك؛ تحقق من الرقم أو الحساب')
    def update_order_status(self,order_id,status): return staff_update_order_status(order_id,status,is_staff=False)
    def send_notification(self,customer_id,message):
        if not self.owner(customer_id): return error('غير مصرح')
        if not message.strip(): return error('الرسالة فارغة')
        with connect() as c: id=c.execute('INSERT INTO notifications(customer_id,message) VALUES(?,?)',(customer_id,message)).lastrowid
        return ok(notification_id=id,delivery='in-app demo inbox')
    def send_confirmation(self,customer_id,appointment_id):
        if not self.owner(customer_id): return error('غير مصرح')
        with connect() as c: a=self._appointment(c,appointment_id)
        if not a: return error('الموعد غير موجود')
        return self.send_notification(customer_id,f'تم تأكيد موعدك رقم {appointment_id} في {a["datetime"]}')
    def send_reminder(self,appointment_id):
        with connect() as c: a=self._appointment(c,appointment_id)
        if not a: return error('الموعد غير موجود')
        return self.send_notification(self.customer_id,f'تذكير بموعدك رقم {appointment_id} في {a["datetime"]}')
    def create_ticket(self,customer_id,description,related=''):
        if not self.owner(customer_id): return error('اختر حسابك أولاً')
        if not description.strip(): return error('وصف الشكوى مطلوب')
        with connect() as c: id=c.execute('INSERT INTO tickets(customer_id,description,related) VALUES(?,?,?)',(customer_id,description,related)).lastrowid
        return ok(ticket_id=id,status='open')
    def handoff_to_human(self,customer_id,reason):
        if not self.owner(customer_id): return error('اختر حسابك أولاً')
        with connect() as c: id=c.execute('INSERT INTO handoffs(customer_id,reason) VALUES(?,?)',(customer_id,reason or 'طلب موظف')).lastrowid
        return ok(handoff_id=id,status='pending',message='تم تسجيل طلب التواصل في قائمة الموظفين التجريبية؛ لا يوجد اتصال مباشر.')

# Explicit model-facing input schemas. Required fields denoted with *.
S='string'; I='integer'
SCHEMAS={
'search_customer':('Find current customer by phone or email',{'phone':S,'email':S}),
'create_customer':('Create new demo customer only from guest session',{'name*':S,'phone*':S,'email*':S}),
'update_customer':('Update own customer details',{'customer_id*':I,'name':S,'phone':S,'email':S}),
'get_services':('Get real service list/prices; pass exact service id or name for specific service, never substitute unknown service',{'service_name':S}),
'get_available_slots':('Check schedule and return alternative dates if unavailable',{'service_id*':S,'date*':S}),
'get_my_appointments':('List current customer appointments to find exact appointment ID',{}),
'book_appointment':('Propose booking after data and availability check; executes only after UI approves identical arguments',{'customer_id*':I,'service_id*':S,'datetime*':S}),
'reschedule_appointment':('Propose change after checking availability; executes only after UI approves',{'appointment_id*':I,'new_datetime*':S}),
'cancel_appointment':('Propose cancellation; executes only after UI approves',{'appointment_id*':I}),
'search_orders':('Find orders belonging to current customer only',{'order_id':I,'customer_id':I}),
'get_order_status':('Read status for owned order',{'order_id*':I}),
'update_order_status':('Staff only. Never call from customer chat; deny requests',{'order_id*':I,'status*':S}),
'send_notification':('Store notification in current customer demo inbox',{'customer_id*':I,'message*':S}),
'send_confirmation':('Store appointment confirmation; already automatically invoked after successful booking/rescheduling, do not duplicate',{'customer_id*':I,'appointment_id*':I}),
'send_reminder':('Store appointment reminder',{'appointment_id*':I}),
'create_ticket':('Register complaint after gathering description and related service/order if known',{'customer_id*':I,'description*':S,'related':S}),
'handoff_to_human':('Queue human support request immediately without persuasion',{'customer_id*':I,'reason*':S})}
def declarations():
    return [{'name':n,'description':d,'parameters':{'type':'object','properties':{k.rstrip('*'):{'type':v} for k,v in props.items()},'required':[k[:-1] for k in props if k.endswith('*')]}} for n,(d,props) in SCHEMAS.items() if n!='update_order_status']
