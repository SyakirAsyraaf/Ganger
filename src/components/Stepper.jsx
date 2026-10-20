export default function Stepper({ steps, current }) {
  return (
    <div className="stepper">
      {steps.map((step, i) => (
        <span key={i} style={{ display: 'contents' }}>
          <div className={`step ${i < current ? 'done' : i === current ? 'active' : ''}`}>
            <div className="step-dot">{i < current ? '✓' : i + 1}</div>
            {step}
          </div>
          {i < steps.length - 1 && <div className={`step-sep ${i < current ? 'done' : ''}`}></div>}
        </span>
      ))}
    </div>
  )
}