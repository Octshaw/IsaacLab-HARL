# Pre-implementation call gate audit

Recorded after scoped baseline, before editing the existing Host. Only the new explicit envelope profile changes dispatch.

| Existing call | Existing scope | New stationary evidence | Retained condition |
|---|---|---|---|
| MobileBasePlan.validate_tracking | Old mobile / C0 / C1 zero q prerequisite | Same native root B0 tracking, actual full geometry in B | Old callers unchanged; plan constructor/world_goal reused only |
| MechanismWindow / BaseHoldMonitor | Moving discrimination / zero q endpoint readiness | Neither runs; no root command; original native stationary readback | Root pose/twist/FD/increment/acceleration checks remain |
| MobileSweptGuard | Route sweep + old zero +/-0.1 degree certificate | Current-actual collision-only self/ground checks plus current-centred lever interval with common ancestors | Original forbidden pairs, adjacent exemptions, 2 mm contact; no global arbitrary-pose proof |
| MobileExecutionControl constructor/prepare/observe/frame_guard | Old plan, zero window, sweep | New narrow composition of NativeBaseProvider and RootMotionWriter.observe_hold; cached actual envelope at ctor/admission/pre/post | Original source unchanged, frame/FK/Jacobian/freshness remain |
| Executor prepare transport reference | transport_q -> original propose -> candidate sanity | Frozen same-clock actual q_ref exposed through transport_q | Original propose, sanity, targets, target verification, commit; integrator not reset |
| Executor post guards | Clock/joint/contact/native/geometry/frame/render | New native/envelope checks at existing mobile protocol hook | Original guards/order unchanged; failure records distinguish reached guards |
| Host constructor/reset/claim | Old mobile case, M1/N1, legal adapter binding | Explicit envelope_hold_profile plus required factory | Original setup/warm2, target, horizon360, 3132 admission, authority |
| Host dispatcher/block | Unique sim.step, D12 | Additional 120 business tick admission cap | Full D12 nonterminal transactions; partial first error stops, no fill |
| Entry diagnostic stop | Old scanning completion assumptions | Stop after 10 nonterminal blocks, retain live claim/binding | No terminal/history/ACK/task C/R/F/U; no Scanner or Camera request |

CPU production_enabled / production_admission stay false. Runtime admission combines independent evidence; endpoints do not prove the whole-dt actual speed assumption.
