import { MotionConfig, motion } from 'framer-motion'
import { Activity, Eye, FileCheck, Lock, MapPinned, ShieldCheck, UserCheck } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import HeroVisual from '../components/HeroVisual'
import { buttonClass } from '../components/ui'

const capabilities = [
  [Eye, 'Person detection and tracking', 'Locate people in footage and follow them across frames.'],
  [MapPinned, 'Restricted-zone entry', 'Flag entry into polygon zones an administrator draws.'],
  [Activity, 'Fall-like motion', 'One selected activity class, evaluated on labelled data.'],
  [FileCheck, 'Explainable alerts', 'Reason codes, evidence and timestamps with each candidate.'],
  [UserCheck, 'Human review', 'Operators confirm, dismiss or escalate every alert.'],
  [ShieldCheck, 'Accountability', 'Role-based access and audit logs.'],
] as const

const steps = [
  ['Ingest', 'An authorized video or stream is received and validated.'],
  ['Detect', 'Frames are sampled; people and selected objects are detected and tracked.'],
  ['Verify', 'Temporal windows and scene rules filter out brief or implausible events.'],
  ['Review', 'A person examines the evidence and decides what happened.'],
]

const pipeline = [
  'Receive', 'Validate', 'Extract frames', 'Detect', 'Track', 'Temporal analysis',
  'Scene context', 'Verification', 'Candidate alert', 'Store evidence', 'Operator review',
]

const stack = [
  'React', 'TypeScript', 'Tailwind CSS', 'Three.js', 'FastAPI', 'SQLAlchemy', 'PostgreSQL',
  'Redis', 'PyTorch', 'OpenCV', 'YOLO', 'ByteTrack', 'Celery', 'Docker', 'Nginx',
]

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <motion.section
      id={id}
      className="mx-auto max-w-6xl px-5 py-16"
      initial={{ opacity: 0, y: 24 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.15 }}
    >
      <h2 className="mb-6 text-2xl font-bold sm:text-3xl">{title}</h2>
      {children}
    </motion.section>
  )
}

export default function Landing() {
  return (
    <MotionConfig reducedMotion="user">
      <div className="aurora min-h-screen">
        <header className="sticky top-0 z-20 border-b border-line bg-bg/80 backdrop-blur">
          <nav aria-label="Main" className="mx-auto flex max-w-6xl items-center gap-6 px-5 py-3">
            <Link to="/" className="mr-auto flex items-center gap-2 font-bold">
              <ShieldCheck className="size-6 text-accent" /> IntelliGuard AI
            </Link>
            {[['capabilities', 'Capabilities'], ['how', 'How it works'], ['privacy', 'Privacy']].map(
              ([id, label]) => (
                <a key={id} href={`#${id}`} className="hidden text-sm text-muted hover:text-ink md:block">
                  {label}
                </a>
              ),
            )}
            <Link to="/login" className={buttonClass}>Sign in</Link>
          </nav>
        </header>

        <main>
          <div className="mx-auto grid max-w-6xl items-center gap-8 px-5 py-12 lg:grid-cols-2">
            <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
              <h1 className="text-4xl leading-tight font-extrabold sm:text-6xl">
                Intelligence Beyond Surveillance.
              </h1>
              <p className="mt-5 text-lg text-muted">
                Transform ordinary video monitoring into context-aware safety intelligence with
                explainable AI.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <a href="#capabilities" className={buttonClass}>Explore Platform</a>
                <Link to="/dashboard" className="rounded-lg border border-line px-4 py-2.5 text-sm font-semibold">
                  Access Dashboard
                </Link>
              </div>
              <p className="mt-6 text-sm text-muted">
                In development: the video analysis features described here are not available yet.
              </p>
            </motion.div>
            <HeroVisual />
          </div>

          <Section id="about" title="Built to support operators, not replace them">
            <p className="max-w-3xl text-muted">
              IntelliGuard AI is designed to help authorized security teams find events worth a
              closer look in video footage, cut down on false alerts and review evidence
              efficiently. A detection is a candidate for review, never proof of an incident.
            </p>
          </Section>

          <Section id="capabilities" title="Planned capabilities">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {capabilities.map(([Icon, title, text]) => (
                <article key={title} className="glass p-5 transition hover:-translate-y-1">
                  <Icon aria-hidden className="mb-3 size-6 text-accent" />
                  <h3 className="font-semibold">{title}</h3>
                  <p className="mt-1 text-sm text-muted">{text}</p>
                </article>
              ))}
            </div>
          </Section>

          <Section id="how" title="How the system works">
            <ol className="grid gap-4 md:grid-cols-4">
              {steps.map(([title, text], i) => (
                <li key={title} className="glass p-5">
                  <span className="text-sm font-bold text-accent">{i + 1}</span>
                  <h3 className="font-semibold">{title}</h3>
                  <p className="mt-1 text-sm text-muted">{text}</p>
                </li>
              ))}
            </ol>
          </Section>

          <Section id="workflow" title="AI processing workflow">
            <ol className="flex flex-wrap gap-2">
              {pipeline.map((step, i) => (
                <li key={step} className="glass px-3 py-2 text-sm">
                  <span className="mr-2 text-accent">{String(i + 1).padStart(2, '0')}</span>
                  {step}
                </li>
              ))}
            </ol>
          </Section>

          <Section id="privacy" title="Privacy and security">
            <ul className="grid gap-3 text-muted sm:grid-cols-2">
              {[
                'No facial recognition or identity tracking.',
                'No automated accusations: people make the decisions.',
                'Passwords are stored only as Argon2 hashes.',
                'Access is limited by role and sign-ins are audited.',
                'Planned: configurable retention and face blurring for evidence.',
                'Planned: access logs for every evidence view.',
              ].map((item) => (
                <li key={item} className="flex gap-2">
                  <Lock aria-hidden className="mt-1 size-4 shrink-0 text-accent" /> {item}
                </li>
              ))}
            </ul>
          </Section>

          <Section id="stack" title="Technology stack">
            <ul className="flex flex-wrap gap-2">
              {stack.map((name) => (
                <li key={name} className="rounded-full border border-line px-3 py-1 text-sm">{name}</li>
              ))}
            </ul>
          </Section>

          <Section id="research" title="Research and innovation">
            <p className="max-w-3xl text-muted">
              The research question: do temporal verification and scene context reduce false alerts
              compared with a detector-only baseline, and what does that cost in recall and delay?
              Both pipelines will be measured on the same labelled data, including unseen scenes.
              Results will be published here only once they have been measured.
            </p>
          </Section>
        </main>

        <footer className="border-t border-line px-5 py-8 text-center text-sm text-muted">
          IntelliGuard AI · Software-only research platform · For authorized video sources only
        </footer>
      </div>
    </MotionConfig>
  )
}
