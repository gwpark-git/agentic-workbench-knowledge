// Display only information reported by the selected owner. A capability is
// insufficient to identify what a particular worker actually received.
export function continuity(profile, row, capability, revision, visits) {
  if (!profile) return '';
  const c = row?.main_context;
  const actual = row?.settings?.observed_at_start;
  const settings = (typeof actual === 'object' && actual) || row?.settings || {};
  const mode = c?.method === 'completed-dialogue' ? 'completed dialogue projection' :
    c?.snapshot_through ? 'Main snapshot through ' + c.snapshot_through :
    c?.method || 'method unreported';
  const lines = [
    'Session Profile ' + profile.profile + ' · activation ' + profile.activation,
    'Designated Main ' + (profile.main || 'unreported'),
    row ? 'Sub ' + row.thread + ' · ' + row.state : 'No Sub selected',
    c?.parent ? 'Parent ' + c.parent + ' · ' + mode +
      (c.through ? ' · updated through ' + c.through : ' · cutoff unreported') :
      (capability?.main_context_inheritance ? 'Inheritance offered · no confirmed parent here' :
        'No inherited context reported'),
    'Last observed rule edition ' + (revision || 'unconfirmed'),
    'Worker settings ' + ([settings.provider, settings.model, settings.effort].filter(Boolean).join(' · ') || 'unreported'),
    'Visits ' + (visits ? 'commissioned here' : 'unavailable for this Sub'),
    'Main intake ' + (profile.parent_intake_available === true ? 'managed receiver available' :
      'no confirmed receiver') + ' · delivery and use require separate evidence'
  ];
  if (c?.parent && profile.main && c.parent !== profile.main)
    lines.push('Parent mismatch. Reconnect before using this context.');
  return lines.join('\n');
}

export function intake(receipt, queued) {
  if (receipt.state === 'AWAITING_PARENT')
    return 'Sub closed to new work. Its report is queued for the next Main turn. Receipt pending.';
  if (receipt.state === 'RETIRED')
    return queued ? 'Managed return retired after waiting for Main. Check Main for the finding and its interpretation.' :
      'Sub retired. This receipt does not verify Main intake.';
  return 'Return pending · ' + receipt.state + '. Inspect the original operation.';
}

// A current connection report cannot establish what reached an earlier turn.
export function answerEvidence(operation, result) {
  const info = result.input_evidence;
  const lines = ['Original request ' + operation];
  if ((result.operation && result.operation !== operation) || (info?.operation && info.operation !== operation))
    return lines.concat('Receipt mismatch. Reconcile this request with its owner.').join('\n');
  if (result.turn) lines.push('Worker turn ' + result.turn);
  if (info?.state !== 'native_input_verified' || !info.native_input_sha256)
    return lines.concat('Original input unverified · ' + (info?.state || 'unreported')).join('\n');
  lines.push('Native input verified · ' + info.native_input_sha256,
    'Main dialogue through ' + (info.main_through || 'unreported for this request'));
  for (const part of info.sources || [])
    lines.push([part.kind, part.bytes + ' bytes', part.sha256].join(' · '));
  lines.push('This receipt covers input delivery. Check the answer for use of the premise. Compaction is unreported.');
  return lines.join('\n');
}
