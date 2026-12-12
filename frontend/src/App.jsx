import { useEffect, useState } from 'react';

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
export default function App() {
  const [token,setToken] = useState(localStorage.getItem('nexa_token') || '');
  const [user,setUser] = useState(null);
  const [mode,setMode] = useState('login');
  const [form,setForm] = useState({name:'',email:'',password:''});
  const [message,setMessage] = useState('');
  const [question,setQuestion] = useState('');
  const [answer,setAnswer] = useState('');
  const [busy,setBusy] = useState(false);
  const [history,setHistory] = useState([]);

  async function request(path, options={}) {
    const response = await fetch(API+path, {
      ...options,
      headers: {'Content-Type':'application/json', ...(token?{Authorization:`Bearer ${token}`}:{ }), ...(options.headers||{})}
    });
    const data = await response.json().catch(()=>({detail:'Unexpected server response'}));
    if (!response.ok) throw new Error(data.detail || 'Request failed');
    return data;
  }
  async function refresh() {
    try {
      const me = await request('/me'); setUser(me);
      const rows = await request('/ai/history'); setHistory(rows);
    } catch { logout(); }
  }
  useEffect(()=>{ if(token) refresh(); },[token]);

  async function submitAuth(e) {
    e.preventDefault(); setBusy(true); setMessage('');
    try {
      const data = await request(mode==='register'?'/auth/register':'/auth/login',
        {method:'POST',body:JSON.stringify(form)});
      localStorage.setItem('nexa_token',data.access_token); setToken(data.access_token);
    } catch(err) { setMessage(err.message); }
    finally { setBusy(false); }
  }
  function logout() { localStorage.removeItem('nexa_token'); setToken(''); setUser(null); setHistory([]); }
  async function ask(e) {
    e.preventDefault(); if(!question.trim()) return;
    setBusy(true); setAnswer(''); setMessage('');
    try { const data=await request('/ai/chat',{method:'POST',body:JSON.stringify({message:question})});
      setAnswer(data.answer); setUser(u=>({...u,credits:data.credits})); setQuestion(''); await loadHistory();
    } catch(err) { setMessage(err.message); }
    finally { setBusy(false); }
  }
  async function loadHistory() { try { setHistory(await request('/ai/history')); } catch {} }
  async function topup() {
    setBusy(true); setMessage('');
    try {
      const order=await request('/payments/order',{method:'POST'});
      if(order.demo) {
        const result=await request('/payments/demo-topup',{method:'POST'});
        setUser(u=>({...u,credits:result.credits})); setMessage(result.message);
      } else {
        if(!window.Razorpay) throw new Error('Razorpay Checkout script did not load. Refresh and try again.');
        const checkout=new window.Razorpay({
          key:order.key_id, amount:order.amount, currency:order.currency, name:order.name,
          description:'50 NexaAI credits', order_id:order.order_id,
          handler: async response => {
            try { const result=await request('/payments/verify',{method:'POST',body:JSON.stringify(response)});
              setUser(u=>({...u,credits:result.credits})); setMessage(result.message);
            } catch(err) { setMessage(err.message); }
          },
          theme:{color:'#6558e8'}
        });
        checkout.open();
      }
    } catch(err) { setMessage(err.message); }
    finally { setBusy(false); }
  }

  if(!token || !user) return <main className="auth-wrap"><section className="auth-card">
    <div className="brand-mark">N</div><p className="eyebrow">YOUR AI WORKSPACE</p><h1>Welcome to NexaAI</h1>
    <p className="muted">One workspace for asking, learning and creating with AI.</p>
    <div className="tabs"><button className={mode==='login'?'active':''} onClick={()=>setMode('login')}>Log in</button><button className={mode==='register'?'active':''} onClick={()=>setMode('register')}>Create account</button></div>
    <form onSubmit={submitAuth}>
      {mode==='register' && <label>Your name<input required minLength="2" value={form.name} onChange={e=>setForm({...form,name:e.target.value})} placeholder="Your name"/></label>}
      <label>Email address<input required type="email" value={form.email} onChange={e=>setForm({...form,email:e.target.value})} placeholder="you@example.com"/></label>
      <label>Password<input required minLength="8" type="password" value={form.password} onChange={e=>setForm({...form,password:e.target.value})} placeholder="At least 8 characters"/></label>
      <button className="primary full" disabled={busy}>{busy?'Please wait…':mode==='register'?'Create account':'Log in'}</button>
    </form>{message && <p className="notice">{message}</p>}
    <p className="tiny">New accounts start with 20 free credits.</p>
  </section></main>;

  return <div className="app-shell">
    <aside className="sidebar"><div className="brand"><span className="brand-mark small">N</span><b>NexaAI</b></div>
      <div className="side-label">WORKSPACE</div><div className="side-item selected">✦ &nbsp; AI Assistant</div>
      <div className="side-label">ACCOUNT</div><div className="side-item">◉ &nbsp; {user.email}</div>
      <div className="side-bottom"><button className="ghost full" onClick={logout}>Log out</button></div>
    </aside>
    <main className="main"><header className="topbar"><div><span className="eyebrow">YOUR WORKSPACE</span><h2>AI Assistant</h2></div>
      <div className="credit-pill">✦ {user.credits} credits</div></header>
      <section className="welcome"><p className="eyebrow">NEXAAI STUDIO</p><h1>What can I help you with?</h1><p className="muted">Ask a question, explore an idea, or get help with your work.</p>
      <form className="prompt-box" onSubmit={ask}><textarea value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask NexaAI anything…" rows="3"/><div className="prompt-footer"><span className="tiny">Each request uses 1 credit</span><button className="primary" disabled={busy || !question.trim()}>{busy?'Thinking…':'Ask AI ↗'}</button></div></form>
      {answer && <article className="answer"><b>✦ NexaAI response</b><p>{answer}</p></article>}
      {message && <p className="notice">{message}</p>}
      <div className="plans"><div><p className="eyebrow">NEED MORE?</p><h3>Keep your ideas flowing</h3><p className="muted">Get 50 additional AI credits for ₹99.</p></div><button className="secondary" disabled={busy} onClick={topup}>Add 50 credits · ₹99</button></div>
      <section className="history"><div className="section-head"><h3>Recent conversations</h3><button className="link" onClick={loadHistory}>Refresh</button></div>
        {history.length===0?<p className="muted">Your conversations will appear here.</p>:history.map(item=><article className="history-item" key={item.id}><b>{item.prompt}</b><p>{item.answer}</p><span className="tiny">{new Date(item.created_at+'Z').toLocaleString()}</span></article>)}
      </section>
    </section></main>
    <script></script>
  </div>;
}
