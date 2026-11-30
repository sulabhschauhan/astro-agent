interface Props {
  kundali: string;
}

export default function ChartPanel({ kundali }: Props) {
  return (
    <details className="card chart-panel">
      <summary>Your chart (kundali)</summary>
      <pre>{kundali}</pre>
    </details>
  );
}
