import { AnalysisRun } from '../components/AnalysisRun';
import { PageHeader } from '../components/ui';
import { assetUrl } from '../services/api';

/** #/analyzing/:id - used by the demo gallery, which starts the analysis on the server itself. */
export default function Analyzing({ id }) {
  return (
    <>
      <PageHeader eyebrow={`Investigation ${id}`} title="Scanning the image" subtitle="Each step below is reported by the backend as it executes." />
      <AnalysisRun investigationId={id} previewUrl={assetUrl(`/api/investigations/${id}/original`)} />
    </>
  );
}
