/* The browser keeps a session ID in memory and renders text without HTML injection. */
const el = id => document.getElementById(id);
let session = crypto.randomUUID(), busy = false, mode = 'connecting', conversationLocked = false;
const copy = {
  en: {
    tagline: 'Antenatal care information · Kenya', language: 'Language',
    heading: 'Antenatal care, made easier to understand.',
    intro: "Ask about pregnancy care, clinic visits, healthy eating and common pregnancy concerns. Explore information from Kenya's Ministry of Health and the World Health Organization.",
    notice: 'For adults only (18+)',
    noticeText: 'Please do not share personal health information. This is a private educational prototype, not a substitute for a doctor or midwife. Use general questions rather than actual patient cases.',
    emergency: 'Emergency contacts in Kenya:', national: 'National emergency services', redcross: 'Kenya Red Cross',
    consent: 'I am 18 or older and will not share personal health information.',
    ask: 'Ask Malaika', hint: 'Choose a question to get started, or ask your own.', reset: 'New chat',
    question: 'Your question', placeholder: 'Ask about antenatal care...', send: 'Send',
    note: 'Chats are not saved to disk.',
    footer: 'Independent educational prototype. Not a clinical or emergency service.',
    offline: 'Local information mode', live: 'Gemini mode', connecting: 'Connecting...', unavailable: 'Service unavailable',
    pending: 'Preparing your answer...', error: 'The service is temporarily unavailable. Please try again. For urgent health concerns, seek medical care immediately or use the emergency numbers above.',
    fallback: 'Local information (Gemini unavailable)', you: 'You', urgent: 'Seek medical care immediately', source: 'Sources',
    examples: ['When should antenatal care begin?', 'What foods are healthy during pregnancy?', 'What are pregnancy danger signs?', 'What should I bring to an antenatal visit?']
  },
  sw: {
    tagline: 'Taarifa za afya wakati wa ujauzito · Kenya', language: 'Lugha',
    heading: 'Elewa huduma za afya wakati wa ujauzito kwa urahisi.',
    intro: 'Uliza kuhusu kliniki ya wajawazito, lishe bora na masuala ya kawaida wakati wa ujauzito. Pata taarifa kutoka Wizara ya Afya ya Kenya na Shirika la Afya Duniani (WHO).',
    notice: 'Kwa watu wazima pekee (miaka 18 na zaidi)',
    noticeText: 'Tafadhali usiweke taarifa binafsi za afya. Huu ni mfano wa programu ya elimu, si mbadala wa daktari au mkunga. Uliza maswali ya jumla badala ya kueleza hali halisi ya mgonjwa.',
    emergency: 'Nambari za dharura nchini Kenya:', national: 'Huduma za dharura za kitaifa', redcross: 'Kenya Red Cross',
    consent: 'Nina umri wa miaka 18 au zaidi na sitatoa taarifa binafsi za afya.',
    ask: 'Uliza Malaika', hint: 'Chagua swali la kuanzia au andika swali lako.', reset: 'Anza upya',
    question: 'Swali lako', placeholder: 'Uliza kuhusu huduma za afya wakati wa ujauzito...', send: 'Tuma',
    note: 'Mazungumzo hayahifadhiwi kwenye diski.',
    footer: 'Mfano huru wa programu ya elimu. Si huduma ya kliniki wala ya dharura.',
    offline: 'Taarifa za ndani', live: 'Hali ya Gemini', connecting: 'Inaunganisha...', unavailable: 'Huduma haipatikani',
    pending: 'Inaandaa jibu lako...', error: 'Huduma haipatikani kwa sasa. Tafadhali jaribu tena. Kwa hali ya dharura, tafuta huduma za afya mara moja au piga nambari za dharura zilizo hapo juu.',
    fallback: 'Taarifa za ndani (Gemini haipatikani)', you: 'Wewe', urgent: 'Tafuta huduma za afya mara moja', source: 'Vyanzo vya taarifa',
    examples: ['Nianze kliniki ya wajawazito lini?', 'Nile vyakula gani wakati wa ujauzito?', 'Dalili za hatari wakati wa ujauzito ni zipi?', 'Nibebe nini ninapoenda kliniki ya wajawazito?']
  }
};
const current = () => copy[el('language').value];
function controls() {
  const enabled = el('confirm').checked && !busy && !conversationLocked && ['offline', 'live'].includes(mode);
  el('send').disabled = !enabled;
  el('question').disabled = !enabled;
  el('reset').disabled = busy;
  el('language').disabled = busy;
  el('confirm').disabled = busy;
  document.querySelectorAll('.example').forEach(button => button.disabled = !enabled);
}
function translate() {
  const d = current();
  document.documentElement.lang = el('language').value;
  const labels = {'tagline':'tagline','language-label':'language','intro-heading':'heading','intro-text':'intro','notice-title':'notice','notice-text':'noticeText','emergency-label':'emergency','national-label':'national','redcross-label':'redcross','consent-text':'consent','conversation-title':'ask','conversation-hint':'hint','reset':'reset','input-label':'question','send':'send','composer-note':'note','footer':'footer'};
  Object.entries(labels).forEach(([id, key]) => el(id).textContent = d[key]);
  el('question').placeholder = d.placeholder;
  el('mode').textContent = d[mode];
  el('examples').replaceChildren();
  d.examples.forEach(q => {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'example'; button.textContent = q;
    button.onclick = () => { el('question').value = q; send(); };
    el('examples').append(button);
  });
  controls();
}
// Render only a tiny formatting subset used by the curated knowledge base.
// User text and all other strings stay plain text, never executable markup.
function inlineText(node, text) {
  text.split(/(\*\*[^*\n]+\*\*)/g).forEach(part => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      const bold = document.createElement('strong'); bold.textContent = part.slice(2,-2); node.append(bold);
    } else node.append(document.createTextNode(part));
  });
}
function renderAnswer(node, text) {
  const body = document.createElement('div'); body.className = 'answer-content';
  let list = null;
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    if (!line) { list = null; continue; }
    if (line.startsWith('- ')) {
      if (!list) { list = document.createElement('ul'); body.append(list); }
      const item = document.createElement('li'); inlineText(item,line.slice(2)); list.append(item);
    } else {
      list = null;
      const heading = line.startsWith('**') && line.endsWith('**') && line.slice(2,-2).indexOf('**') === -1;
      const paragraph = document.createElement(heading ? 'h3' : 'p');
      inlineText(paragraph,line); body.append(paragraph);
    }
  }
  node.append(body);
}
function addMessage(who, text, response = null) {
  const node = document.createElement('article');
  const urgent = response?.route === 'URGENT_REFERRAL';
  node.className = 'message ' + who + (urgent ? ' urgent' : '');
  const title = document.createElement('div'); title.className = 'message-title';
  title.textContent = who === 'user' ? current().you : urgent ? current().urgent : 'Malaika AI';
  node.append(title);
  if (who === 'assistant') renderAnswer(node,text);
  else { const body = document.createElement('p'); body.className = 'message-body'; body.textContent = text; node.append(body); }
  if (response) {
    if (response.path === 'local_fallback') {
      const label = document.createElement('small');
      label.className = 'fine';
      label.textContent = current().fallback;
      node.append(label);
    }
    const sources = [...new Map(response.sources.map(s => [s.url,s])).values()];
    if (sources.length) {
      const label = document.createElement('div'); label.className = 'sources-title'; label.textContent = current().source; node.append(label);
      sources.forEach((source, i) => {
        const line = document.createElement('div'); line.className = 'source';
        const link = document.createElement('a');
        // Source URLs come from the local registry, not the language model.
        if (!source.url.startsWith('https://')) return;
        link.href = source.url; link.target = '_blank'; link.rel = 'noopener noreferrer';
        link.textContent = `[${i+1}] ${source.publisher} · ${source.title}`;
        line.append(link); node.append(line);
      });
    }
    if (response.safety_message) {
      const foot = document.createElement('small'); foot.className = 'fine'; foot.textContent = response.safety_message; node.append(foot);
    }
  }
  el('messages').append(node);
  // Start long answers at their heading so readers do not miss the opening.
  el('messages').scrollTop = who === 'assistant' ? node.offsetTop - el('messages').offsetTop : el('messages').scrollHeight;
}
async function send() {
  const q = el('question').value.trim();
  if (!q || !el('confirm').checked || busy || !['offline','live'].includes(mode)) return;
  busy = true; controls(); const lang = el('language').value;
  addMessage('user',q); el('question').value = ''; el('request-status').textContent = current().pending;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 145000);
  try {
    const res = await fetch('/api/chat', {method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:session,question:q,language:lang,adult_confirmed:true})});
    if (!res.ok) throw new Error('Request failed');
    const r = await res.json(); addMessage('assistant',r.answer,r);
    if (r.route === 'URGENT_REFERRAL') conversationLocked = true;
  } catch { addMessage('assistant',current().error); }
  finally { clearTimeout(timeout); busy = false; controls(); el('request-status').textContent = ''; el('question').focus(); }
}
el('chat-form').addEventListener('submit',e => {e.preventDefault();send();});
el('language').addEventListener('change',translate);
el('confirm').addEventListener('change',controls);
el('reset').addEventListener('click',async () => {
  busy = true; controls();
  try { await fetch('/api/reset',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:session})}); }
  finally { session=crypto.randomUUID(); conversationLocked=false; el('messages').replaceChildren(); el('question').value=''; busy=false; controls(); }
});
fetch('/api/config').then(r => {if (!r.ok) throw new Error('Configuration unavailable'); return r.json();}).then(c => {mode=c.mode;el('question').maxLength=c.max_input;translate();}).catch(() => {mode='unavailable';translate();});
translate();
