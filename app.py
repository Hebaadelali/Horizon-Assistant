"""Web interface:  streamlit run app.py"""
import logging, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import streamlit as st
import database
from service import Assistant, MAX_ATTEMPTS, load_resources

st.set_page_config(page_title="Horizon Assistant", page_icon=":material/support_agent:")

LANGUAGES = {"en": "English", "ar": "العربية"}

TEXT = {
    "en": {
        "subtitle": "HR, IT, Finance and company questions",
        "guest": "Guest",
        "guest_hint": "Sign in to ask about your own leave balance, deductions or bonus, "
                      "or to open a support ticket. Company policies are available without signing in.",
        "sign_in_title": "Sign in",
        "emp_id": "Employee ID",
        "emp_id_hint": "e.g. EMP001",
        "full_name": "Full name",
        "sign_in": "Sign in",
        "sign_out": "Sign out",
        "new_chat": "New chat",
        "mismatch": "Employee ID and name do not match. {left} attempt(s) left.",
        "locked": "Too many failed attempts. Sign-in is locked for this session.",
        "welcome": "How can I help?",
        "welcome_user": "Hello {name}, how can I help?",
        "suggestions": ["How many annual leave days do employees get?",
                        "What is the work-from-home policy?",
                        "I can't connect to the VPN",
                        "How do I dispute a salary deduction?"],
        "suggestions_user": ["How many leave days do I have left?",
                             "Why was a deduction made from my salary?",
                             "I can't connect to the VPN",
                             "What is the work-from-home policy?"],
        "placeholder": "Ask a question",
        "working": "Working on it...",
        "error": "Something went wrong ({kind}). Please try again.",
        "used": "Used: ",
        "tools": {"search_company_docs": "company policies", "get_employee_info": "your record",
                  "web_search": "web search", "create_support_ticket": "support ticket"},
        "review": "Review the ticket",
        "review_note": "Nothing is saved until you submit.",
        "priority": "Priority",
        "submit": "Submit ticket",
        "cancel": "Cancel",
        "my_tickets": "My tickets",
        "no_tickets": "No tickets yet.",
        "columns": {"ticket_id": "Ticket", "category": "Category", "priority": "Priority",
                    "status": "Status", "submission_date": "Created"},
    },
    "ar": {
        "subtitle": "الموارد البشرية وتقنية المعلومات والمالية وأسئلة الشركة",
        "guest": "زائر",
        "guest_hint": "سجّل الدخول للاستفسار عن رصيد إجازاتك أو الخصومات أو المكافأة، "
                      "أو لفتح تذكرة دعم. سياسات الشركة متاحة بدون تسجيل الدخول.",
        "sign_in_title": "تسجيل الدخول",
        "emp_id": "رقم الموظف",
        "emp_id_hint": "مثال: EMP001",
        "full_name": "الاسم الكامل",
        "sign_in": "دخول",
        "sign_out": "تسجيل الخروج",
        "new_chat": "محادثة جديدة",
        "mismatch": "رقم الموظف والاسم غير متطابقين. المحاولات المتبقية: {left}.",
        "locked": "تجاوزت عدد المحاولات المسموح. تم إيقاف تسجيل الدخول في هذه الجلسة.",
        "welcome": "كيف يمكنني مساعدتك؟",
        "welcome_user": "مرحباً {name}، كيف يمكنني مساعدتك؟",
        "suggestions": ["كم يوم إجازة سنوية يحصل عليها الموظفون؟",
                        "ما هي سياسة العمل من المنزل؟",
                        "لا أستطيع الاتصال بالـ VPN",
                        "كيف أعترض على خصم من الراتب؟"],
        "suggestions_user": ["كم يوم إجازة متبقي لي؟",
                             "لماذا تم خصم مبلغ من راتبي؟",
                             "لا أستطيع الاتصال بالـ VPN",
                             "ما هي سياسة العمل من المنزل؟"],
        "placeholder": "اكتب سؤالك",
        "working": "جارٍ المعالجة...",
        "error": "حدث خطأ ({kind}). حاول مرة أخرى.",
        "used": "المصادر: ",
        "tools": {"search_company_docs": "سياسات الشركة", "get_employee_info": "سجلك",
                  "web_search": "بحث الإنترنت", "create_support_ticket": "تذكرة دعم"},
        "review": "مراجعة التذكرة",
        "review_note": "لن يتم حفظ أي شيء قبل الإرسال.",
        "priority": "الأولوية",
        "submit": "إرسال التذكرة",
        "cancel": "إلغاء",
        "my_tickets": "تذاكري",
        "no_tickets": "لا توجد تذاكر حتى الآن.",
        "columns": {"ticket_id": "التذكرة", "category": "التصنيف", "priority": "الأولوية",
                    "status": "الحالة", "submission_date": "تاريخ الإنشاء"},
    },
}

# each paragraph follows its own language direction (Arabic RTL, English LTR)
st.markdown("<style>[data-testid='stChatMessage'] p, [data-testid='stChatMessage'] li "
            "{unicode-bidi: plaintext; text-align: start;}</style>", unsafe_allow_html=True)


@st.cache_resource(show_spinner="Loading the knowledge base...")
def resources():
    return load_resources()


state = st.session_state
if "bot" not in state:
    state.bot, state.history, state.drafts = Assistant(*resources()), [], []
bot = state.bot

with st.sidebar:
    lang = st.radio("Language", list(LANGUAGES), format_func=LANGUAGES.get, horizontal=True,
                    key="lang", label_visibility="collapsed")
t = TEXT[lang]
if lang == "ar":  # the whole page, not only the messages, reads right to left
    st.markdown("<style>[data-testid='stSidebar'], [data-testid='stMainBlockContainer'], "
                "[data-testid='stBottom'] {direction: rtl;} "
                "[data-testid='stHeading'], [data-testid='stCaptionContainer'], "
                "[data-testid='stMarkdownContainer'] {text-align: start;}</style>", unsafe_allow_html=True)


def clear():
    state.history, state.drafts = [], []


def run(action):
    try:
        with st.spinner(t["working"]):
            reply = action()
    except Exception as e:
        logging.getLogger("horizon").exception("request failed")
        bot.new_chat()
        state.drafts = []
        state.history.append(("assistant", t["error"].format(kind=type(e).__name__), []))
        return
    state.drafts = reply.pending
    if not reply.pending:
        state.history.append(("assistant", reply.text, reply.tools))


user = bot.session.user
with st.sidebar:
    st.subheader("Horizon")
    if user:
        with st.container(border=True):
            st.markdown(f"**{user['employee_name']}**  \n{user['department']} · {user['employee_id']}")
        if st.button(t["sign_out"], use_container_width=True):
            bot.logout()
            clear()
            st.rerun()
    else:
        st.caption(t["guest"])
        with st.form("login"):
            emp_id = st.text_input(t["emp_id"], placeholder=t["emp_id_hint"], disabled=bot.locked)
            name = st.text_input(t["full_name"], disabled=bot.locked)
            submitted = st.form_submit_button(t["sign_in"], disabled=bot.locked, use_container_width=True)
        if submitted and bot.login(emp_id, name):
            clear()
            st.rerun()
        if bot.locked:
            st.error(t["locked"])
        elif submitted:
            st.error(t["mismatch"].format(left=MAX_ATTEMPTS - bot.failures))
    if st.button(t["new_chat"], use_container_width=True):
        bot.new_chat()
        clear()
        st.rerun()
    if user:
        with st.expander(t["my_tickets"]):
            rows = [{t["columns"][k]: r[k] for k in t["columns"]} for r in database.my_tickets(user["employee_id"])]
            if rows:
                st.dataframe(rows, hide_index=True, use_container_width=True)
            else:
                st.caption(t["no_tickets"])

st.title("Horizon Assistant")
st.caption(t["subtitle"])
if not user:
    st.info(t["guest_hint"])

if not state.history and not state.drafts:
    st.subheader(t["welcome_user"].format(name=user["employee_name"].split()[0]) if user else t["welcome"])
    options = t["suggestions_user"] if user else t["suggestions"]
    for column, text in zip(st.columns(2), (options[:2], options[2:])):
        for option in text:
            if column.button(option, key=f"suggest_{lang}_{option}", use_container_width=True):
                state.pending = option

for role, text, tools in state.history:
    with st.chat_message(role):
        st.markdown(text)
        if tools:
            st.caption(t["used"] + ", ".join(dict.fromkeys(t["tools"].get(x, x) for x in tools)))

if state.drafts:
    with st.container(border=True):
        st.subheader(t["review"])
        for d in state.drafts:
            st.markdown(f"**{d['category']}** · {t['priority']}: **{d['priority']}**")
            st.text(d["problem_description"])
        st.caption(t["review_note"])
        yes, no = st.columns(2)
        approve = yes.button(t["submit"], type="primary", use_container_width=True)
        reject = no.button(t["cancel"], use_container_width=True)
        if approve or reject:
            run(lambda: bot.decide(approve))
            st.rerun()

question = st.chat_input(t["placeholder"], disabled=bool(state.drafts)) or state.pop("pending", None)
if question:
    state.history.append(("user", question, []))
    with st.chat_message("user"):
        st.markdown(question)
    run(lambda: bot.ask(question))
    st.rerun()
