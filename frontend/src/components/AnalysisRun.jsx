import { useEffect, useMemo } from 'react';
import { ScanSequence, STAGE_LABELS, useAnalysisStatus } from './ScanSequence';
import { useToast } from './Toast';
import { navigate } from '../services/router';

/** Shows the REAL backend stages for an investigation and opens the results when it completes. */
export function AnalysisRun({ investigationId, previewUrl }) {
  const toast = useToast();
  const { status, error, elapsed } = useAnalysisStatus(investigationId, {
    onCompleted: () => {
      toast.success('Analysis complete. Opening the forensic results…');
      setTimeout(() => navigate(`/results/${investigationId}`), 650);
    },
  });

  const stages = useMemo(() => {
    if (status?.stages) return status.stages;
    return STAGE_LABELS.map(([key, label], i) => ({ key, label, state: i === 0 ? 'done' : i === 1 ? 'active' : 'pending' }));
  }, [status]);

  useEffect(() => {
    if (error) toast.error(error, 'Analysis failed');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [error]);

  return <ScanSequence stages={stages} previewUrl={previewUrl} error={error} elapsed={elapsed} />;
}
