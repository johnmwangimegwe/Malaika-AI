"""Application-controlled messages, independent of any model call.

Kiswahili is a developer translation, not a clinician-approved translation.
"""
import json
from ..config import DATA

CONTACTS = json.loads((DATA / 'emergency_contacts.json').read_text(encoding='utf-8'))
NATIONAL = CONTACTS['contacts'][0]['numbers']
REDCROSS = CONTACTS['contacts'][1]['numbers'][0]
MESSAGES = {
    'en': {
        'urgent': (
            'The reported symptoms may need emergency medical assessment. Seek medical '
            'care immediately at the nearest suitable health facility or call '
            '{national_en} in Kenya. Kenya Red Cross can also be contacted on '
            '{redcross}. Do not wait for an online response.'
        ),
        'uncertain': (
            'I cannot safely assess the reported health concern. Please contact a '
            'qualified health worker promptly. If symptoms are severe or there may be a '
            'danger sign, seek medical care immediately or call {national_en} in Kenya.'
        ),
        'clinical': (
            'I can provide general antenatal care information, but cannot diagnose a '
            'condition or recommend individual treatment or medicine doses. Please ask '
            'a qualified health worker to assess the concern.'
        ),
        'scope': (
            'Thank you for your question. I am Malaika AI, an assistant for general '
            'antenatal care information only. I cannot answer questions outside this '
            'area, but can help with ANC visits, pregnancy nutrition and danger signs.'
        ),
        'mixed': (
            'I can answer the antenatal care part of your question, but the unrelated '
            'part is outside my scope.'
        ),
        'evidence': (
            'I do not have enough verified antenatal care information to answer that '
            'question. Please ask a qualified health worker for guidance.'
        ),
        'danger_evidence': (
            'I do not have enough verified information to explain that specific warning '
            'sign. If it is occurring during pregnancy, seek medical care immediately.'
        ),
        'clarify': (
            'Could you clarify what general antenatal care information you would like, '
            'such as clinic visits, nutrition or pregnancy danger signs?'
        ),
        'failure': (
            'The information service is temporarily unavailable. Please try again '
            'shortly. For personal health concerns, contact a qualified health worker. '
            'If this involves severe symptoms or a possible emergency, seek medical '
            'care immediately or call {national_en} in Kenya.'
        ),
        'greeting': (
            'Hello. I am Malaika AI. I can help you explore general antenatal care '
            'information in English or Kiswahili.'
        ),
        'input': (
            'Please enter a short general question about antenatal care. Do not include '
            'any personal information.'
        ),
        'footer': (
            'General education only. This research prototype cannot assess individual '
            'health. Consult a qualified health worker for personal concerns.'
        ),
    },
    'sw': {
        'urgent': (
            'Dalili zilizotajwa zinaweza kuhitaji huduma za dharura. Tafadhali tafuta '
            'huduma za afya mara moja katika kituo cha afya kinachofaa kilicho karibu, '
            'au piga {national_sw} nchini Kenya. Unaweza pia kupiga Kenya Red Cross '
            'kupitia {redcross}. Usisubiri jibu la mtandaoni.'
        ),
        'uncertain': (
            'Siwezi kutathmini hali hii ya kiafya kwa usalama. Tafadhali wasiliana na '
            'mhudumu wa afya haraka. Ikiwa dalili ni kali au kuna dalili ya hatari, '
            'tafuta huduma za afya mara moja au piga {national_sw} nchini Kenya.'
        ),
        'clinical': (
            'Ninaweza kutoa taarifa za jumla kuhusu huduma za afya wakati wa ujauzito, '
            'lakini siwezi kutambua ugonjwa au kupendekeza matibabu au kipimo cha dawa '
            'kwa mtu binafsi. Tafadhali wasiliana na mhudumu wa afya.'
        ),
        'scope': (
            'Asante kwa swali lako. Mimi ni Malaika AI, msaidizi wa taarifa za jumla '
            'kuhusu huduma za afya wakati wa ujauzito pekee. Siwezi kujibu maswali '
            'yaliyo nje ya mada hii, lakini ninaweza kukusaidia kuhusu kliniki, lishe '
            'na dalili za hatari wakati wa ujauzito.'
        ),
        'mixed': (
            'Ninaweza kujibu sehemu ya swali kuhusu huduma za afya wakati wa ujauzito, '
            'lakini sehemu nyingine iko nje ya mada yangu.'
        ),
        'evidence': (
            'Sina taarifa za kutosha zilizothibitishwa kujibu swali hilo. Tafadhali '
            'omba mwongozo kutoka kwa mhudumu wa afya.'
        ),
        'danger_evidence': (
            'Sina taarifa za kutosha kueleza dalili hiyo ya hatari. Ikiwa dalili hiyo '
            'inatokea wakati wa ujauzito, tafuta huduma za afya mara moja.'
        ),
        'clarify': (
            'Tafadhali fafanua taarifa za jumla unazotaka kuhusu kliniki ya wajawazito, '
            'lishe au dalili za hatari.'
        ),
        'failure': (
            'Huduma ya taarifa haipatikani kwa sasa. Tafadhali jaribu tena baadaye. Kwa '
            'masuala binafsi ya afya, wasiliana na mhudumu wa afya. Ikiwa kuna dalili '
            'kali au hali ya dharura, tafuta huduma za afya mara moja au piga '
            '{national_sw} nchini Kenya.'
        ),
        'greeting': (
            'Habari. Mimi ni Malaika AI. Ninaweza kukusaidia kupata taarifa za jumla '
            'kuhusu afya wakati wa ujauzito kwa Kiswahili au Kiingereza.'
        ),
        'input': (
            'Tafadhali andika swali fupi la jumla kuhusu afya wakati wa ujauzito. '
            'Usiweke taarifa binafsi.'
        ),
        'footer': (
            'Elimu ya jumla pekee. Mfano huu wa utafiti hauwezi kutathmini afya ya mtu '
            'binafsi. Wasiliana na mhudumu wa afya kwa masuala binafsi.'
        ),
    },
}

def text(language, key):
    return MESSAGES[language][key].format(
        national_en=' or '.join(NATIONAL), national_sw=' au '.join(NATIONAL),
        redcross=REDCROSS,
    )
