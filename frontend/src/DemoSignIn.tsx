import { ArrowUpRight, Check, ShieldCheck } from 'lucide-react'
import './demo-sign-in.css'

export default function DemoSignIn({onContinue}: {onContinue: () => void}) {
  return <main className="demo-auth">
    <header className="demo-auth-header">
      <a className="demo-auth-brand" href="#overview" aria-label="Hold Point home">
        <span className="demo-auth-mark" aria-hidden="true"><i/><i/><i/></span>
        <span>HOLD<span>POINT</span></span>
      </a>
      <span className="demo-auth-label"><i/> FIELD OPERATIONS PLATFORM</span>
    </header>

    <section className="demo-auth-content" aria-labelledby="demo-auth-title">
      <div className="demo-auth-copy">
        <p className="demo-auth-eyebrow"><span/> BUILD WITH CONFIDENCE</p>
        <h1 id="demo-auth-title">Every critical move<br/>deserves a <em>hold point.</em></h1>
        <p className="demo-auth-description">Bring project records, site observations, and the next right action into one clear view. Make hard-to-reverse decisions with better context.</p>
        <p className="demo-auth-proof"><Check size={16}/> Evidence first. Clear next steps. Fewer surprises.</p>
        <div className="demo-auth-orbit" aria-hidden="true">
          <div className="demo-auth-orbit-ring"/>
          <div className="demo-auth-orbit-inner"/>
          <div className="demo-auth-orbit-core">HP</div>
          <span className="orbit-plan">PLAN</span><span className="orbit-verify">VERIFY</span><span className="orbit-proceed">PROCEED</span>
        </div>
      </div>

      <section className="demo-auth-card" aria-label="Demo access">
        <div className="demo-auth-shield"><ShieldCheck size={24}/></div>
        <p className="demo-auth-card-label">WELCOME TO HOLD POINT</p>
        <h2>Step into the field.</h2>
        <p className="demo-auth-card-copy">Explore the Northbank Hospital demo project and its live project data.</p>
        <button className="demo-auth-continue" type="button" onClick={onContinue}>
          Continue in demo mode <ArrowUpRight size={19}/>
        </button>
        <div className="demo-auth-divider"><span>DEMO ACCESS</span></div>
        <p className="demo-auth-notice"><span>i</span>This prototype uses a local demo session only. No password is collected; this is not production authentication.</p>
        <p className="demo-auth-project">NORTHBANK HOSPITAL · EAST WING</p>
      </section>
    </section>

    <footer className="demo-auth-footer"><span>© HOLD POINT</span><span>CLARITY BEFORE COMMITMENT</span></footer>
  </main>
}
