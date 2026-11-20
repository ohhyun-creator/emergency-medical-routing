# Crew care requirements and additional resources

Approved scope: put crew-selected clinical needs first, keep four existing
bed/facility choices visible, and put further resources in an expandable group.
Keep unknown hospitals in the existing bounded candidate list. No diagnostic
inference or automatic clinical eligibility decisions.

Clinical choices: major trauma, stroke, cardiovascular emergency, pediatric,
obstetric, and severe burn. Each shows exact relevant public procedure entries
from the existing detail endpoint, and related registered departments where
applicable. No single procedure or department implies suitability for the whole
clinical category. Trauma has no direct overall capability entry in this data.
The endpoint has no procedure input timestamp, so current treatment readiness
remains unconfirmed and requires a call even when a procedure is registered as
available. Local query time is explicitly separate from unknown source time.
Clinical choices do not change the resource/ETA candidate ordering.

Additional resources: 7 ICU types, 3 negative-pressure isolation choices,
3 surgery/delivery/treatment facilities and 4 equipment entries. All are existing
normalized NEMC resource fields; no new data is invented. Boolean equipment
flags render as registered possible/impossible; missing values remain unknown.
Baseline capacity never substitutes for availability. Existing 30-minute
freshness handling remains in force.

Selected conditions stay visible with the additional section collapsed and
appear next to the contact record. Both clinical and resource choices are bound
to acceptance records. Changing either clears previous acceptance and route
selection. Requirements are locked during transfer. Data failures do not block
route requests and never turn unknown capability into an exclusion.

Validation: normalized national response inspected (530 institutions); resource
presence varied by institution. A detail response had registered departments but
no procedures, which must remain unknown. Domain tests cover mapping, missing
capacity, boolean rendering, partial clinical evidence, acceptance invalidation
and query scope. Type-check/build and static UI rendering also verify the change.
Actual crew workflow and phone navigation require field evaluation.

Rollback: the prior saved Site version 18 and original version 11 are retained.
Original transport screen and hospital data source are unchanged.
