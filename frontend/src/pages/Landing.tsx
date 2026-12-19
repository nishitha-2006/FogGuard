import { ArrowDown, ArrowRight, ArrowUpRight, ChartNoAxesCombined, CloudFog, Compass, GitBranch, MapPin, Route, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Brand } from '../components/Layout'

const features = [
  { title: 'Plan a winter route', detail: 'Explore an I-70 trip between Denver and Vail, with weather observations along the way.', icon: Route, to: '/route-planner' },
  { title: 'Review road hazards', detail: 'See where fog, ice, and wind appear in the sample corridor and what each alert describes.', icon: ShieldCheck, to: '/risk-analysis' },
  { title: 'Explore visibility', detail: 'Compare visibility across three time windows in a documented winter scenario.', icon: ChartNoAxesCombined, to: '/analytics' },
]

export function Landing() {
  return <div className="landing">
    <header className="landing-header">
      <div className="landing-container landing-nav">
        <Brand />
        <nav aria-label="Main navigation">
          <a href="#tools">Explore tools</a>
          <Link to="/weather">Weather intelligence</Link>
          <Link to="/route-risk">Live route risk</Link>
        </nav>
        <Link to="/dashboard" className="button secondary landing-launch">Dashboard <ArrowUpRight size={15} /></Link>
      </div>
    </header>
    <main>
      <section className="hero">
        <div className="landing-container hero-inner">
          <div className="hero-copy">
            <div className="eyebrow"><CloudFog size={16} /> Winter travel intelligence</div>
            <h1>See the road<br /><em>ahead.</em></h1>
            <p>Explore winter routes, visibility, and road hazards in one place before you head into the mountains.</p>
            <div className="hero-actions">
              <Link to="/dashboard" className="button primary">Open dashboard <ArrowRight size={18} /></Link>
              <a href="#tools" className="button hero-secondary">Explore tools <ArrowDown size={16} /></a>
            </div>
            <div className="hero-note"><span /> Phase 1 preview · Sample conditions only</div>
          </div>
          <Link className="hero-route" to="/route-planner">
            <div className="hero-route-header"><span><MapPin size={15} /> Sample corridor</span><ArrowUpRight size={16} /></div>
            <strong>Denver <ArrowRight size={17} /> Vail</strong>
            <span className="hero-route-location"><GitBranch size={14} /> I-70 · Colorado Rockies</span>
          </Link>
        </div>
      </section>
      <section id="tools" className="tools-section landing-container">
        <header><div className="eyebrow"><Compass size={15} /> The toolkit</div><h2>Prepare for the mountain drive</h2></header>
        <div className="feature-grid">{features.map(({ title, detail, icon: Icon, to }) =>
          <Link to={to} className="feature-card" key={to}>
            <div className="feature-top"><span className="metric-icon cyan"><Icon size={21} /></span><ArrowUpRight size={18} /></div>
            <h3>{title}</h3><p>{detail}</p>
          </Link>
        )}</div>
      </section>
    </main>
    <footer className="landing-footer"><div className="landing-container"><Brand /><span>Winter travel intelligence · Phase 1</span></div></footer>
  </div>
}
