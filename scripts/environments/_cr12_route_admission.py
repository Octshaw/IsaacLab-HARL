"""Proposal-only previews and current-source transport admission for prepared teams."""
from hashlib import sha256
from itertools import combinations
from time import perf_counter

import numpy as np

import _cr12_task_station_planar_contract as planar
from _cr12_point_to_point import RouteUnavailable, peer_disks, select
from _cr12_route_refinement import egress_prefix, parked_geometry, transport_geometry
from _cr12_route_compatibility import compare_routes, route_envelope
from _cr12_runtime_support import DriveCheckError


class TeamRouteAdmission:
    def __init__(self, runtime):
        self.runtime = runtime
        self.clear_open()

    def clear_open(self):
        self.previews = {}
        self.occupancy = {}
        self.proposal_order = {}

    def _clock(self):
        slots = self.runtime.slots
        clock = tuple(slots[0].sample['clock'])
        if any(not s.source_valid or tuple(s.sample['clock']) != clock for s in slots):
            raise ValueError('Route arbitration needs team feedback from one validated boundary')
        return clock

    def waiting_inputs(self, slot):
        """Only reuse the last refusal while all geometric inputs and plans still match."""
        rows = []
        for s in self.runtime.slots:
            sample = s.sample
            geometry = sha256()
            for value in (sample['carrier']['pose_xyzw'], sample['carrier']['pose'], sample['q'], sample['dq'],
                          *(sample['body_poses'][k] for k in sorted(sample['body_poses']))):
                geometry.update(np.asarray(value, dtype=np.float64).tobytes())
            session = s.session
            if session is not None and session.phase == 'TRANSPORT_JOINT_HOLD':
                geometry.update(np.asarray(session.transport_q_hold, dtype=np.float64).tobytes())
            elif session is not None and session.phase == 'IDLE_MAINTENANCE':
                geometry.update(np.asarray(session.idle_q_reference, dtype=np.float64).tobytes())
            elif session is None and self.runtime.servo_team is not None:
                hold = self.runtime.servo_team.holds.get(s.robot)
                if hold is not None:
                    geometry.update(np.asarray(hold, dtype=np.float64).tobytes())
            if 'root_pose' in sample:
                geometry.update(np.asarray(sample['root_pose'], dtype=np.float64).tobytes())
            rows.append((id(s.binding), getattr(s.binding, 'task_id', None), id(s.request),
                         s.phase, getattr(session, 'phase', None), s.route_submitted, geometry.digest(),
                         None if s.plan is None else s.plan['metrics']['target_sha256']))
        return tuple(rows), tuple(self.runtime.scenario.station(slot.robot, slot.binding.task_id))

    def _side(self, slot, plan=None, index=0, task=None, scope='actual_occupancy'):
        runtime = self.runtime
        targets = () if plan is None else plan['C'][index:]
        session = slot.session
        if session is not None and session.phase == 'TRANSPORT_JOINT_HOLD':
            hold = session.transport_q_hold
        elif plan is None and session is not None and session.phase == 'IDLE_MAINTENANCE':
            hold = session.idle_q_reference
        elif session is None and runtime.servo_team is not None:
            hold = runtime.servo_team.holds.get(slot.robot)
        else:
            hold = None
        # A new continuation latches q from the actual launch sample. An existing
        # waiting transport retains its measured hold through launch.
        projected = None
        if runtime.servo_team is not None:
            from _cr12_formal_servo import projected_joint
            limit = runtime.profile.servo_settings.get('max_velocity_rad_s', .2)
            projected = projected_joint(slot.sample, limit)
        envelope = route_envelope(runtime.context['robots'][slot.robot], slot.sample, targets,
                                  transport_q=hold, projected_q=projected)
        identity = dict(robot=slot.robot, task=task, scope=scope, phase=slot.phase,
                        source=slot.source_ref, clock=list(slot.sample['clock']),
                        q_hold=np.asarray(slot.sample['q'] if hold is None else hold).tolist(),
                        next_packet=index, packets_remaining=envelope.packets,
                        binding=None if slot.binding is None else slot.binding.summary())
        if plan is not None:
            identity.update(profile=plan['profile'], scenario=plan['scenario']['file_sha256'],
                            station=plan['station'], packet_sha256=plan['metrics']['target_sha256'],
                            B0_xyzw=plan['B0_xyzw'].tolist(), M0=plan['M0'].tolist(),
                            peer_disks=plan['point_to_point']['peer_disks'])
        return envelope, identity

    def _current_side(self, peer):
        bound_task = None if peer.binding is None else peer.binding.task_id
        if peer.phase == 'ROUTE' and peer.route_submitted < peer.plan['target_count']:
            return self._side(peer, peer.plan, peer.route_submitted, bound_task, 'remaining_route')
        return self._side(peer, task=bound_task)

    def _compare(self, side, accepted, *, launch, checked_peers=None):
        runtime = self.runtime
        candidate, identity = side
        checks = []
        witness = None
        for peer in runtime.slots:
            if peer.robot == identity['robot']:
                continue
            peer_side = None if launch else self.previews.get((peer.robot, accepted.get(peer.robot)))
            if peer_side is None:
                # Within an OPEN the team is immutable. Actual admission is
                # sequential and also sees plans admitted earlier at this post.
                if not launch and peer.robot in self.occupancy:
                    peer_side = self.occupancy[peer.robot]
                else:
                    peer_side = self._current_side(peer)
                    if not launch:
                        self.occupancy[peer.robot] = peer_side
            other, other_identity = peer_side
            if checked_peers is not None:
                checked_peers.append((peer,other,other_identity))
            if identity.get('candidate_source')=='START_OVERLAP_EGRESS':
                for geometry in (candidate,other):
                    if (geometry.projected is None or any(not np.isfinite(a).all()
                            for side in (geometry,geometry.projected) for a in (side.lower,side.upper))):
                        raise ValueError('Incomplete team geometry for egress')
            result = compare_routes(candidate, other)
            checks.append(dict(peer=other_identity, envelope_bytes=other.nbytes, **result))
            if not result['compatible']:
                witness = dict(reason='concurrent_route_aabb', robot=identity['robot'], task=identity['task'],
                               blocker=peer.robot, candidate=identity, peer=other_identity,
                               first_conflict=result['first_conflict'], scope='current_compiled_schedule')
                break
        runtime.event('team_route_check', stage='launch' if launch else 'preclaim',
                      candidate=identity, envelope_bytes=candidate.nbytes,
                      envelope_s=candidate.preparation_s, comparisons=checks)
        return witness

    def proposal(self, robot, task, accepted, *, source_clock=None):
        runtime = self.runtime
        clock = self._clock()
        if source_clock is not None and clock != tuple(source_clock):
            raise ValueError('Route preview source differs from the sampled OPEN')
        slot = runtime.slots[robot]
        self.proposal_order.setdefault((robot, task), len(self.proposal_order))
        if slot.requests_started or slot.session is not None:
            runtime.event('route_preview_deferred', robot_id=robot, task_id=task, clock=list(clock),
                          reason='continuation_needs_measured_transport_configuration')
            return None
        samples = [s.sample for s in runtime.slots]
        started = perf_counter()
        try:
            plan = planar.compile_trajectory(slot.sample, profile=runtime.profile.CANDIDATE,
                robot_id=robot, task_id=task, first_route=True, scenario=runtime.scenario,
                peer_footprints=peer_disks(samples, robot), **runtime._planning_arguments())
        except RouteUnavailable as error:
            return dict(reason='current_planner_unavailable', robot=robot, task=task, clock=list(clock),
                        source=slot.source_ref, route=error.route)
        elapsed = perf_counter() - started
        side = self._side(slot, plan, task=task, scope='fresh_proposal')
        side[1]['compile_s'] = elapsed
        witness = self._compare(side, dict(accepted), launch=False)
        if witness is None:
            self.previews[robot, task] = side
        return witness

    def egress_candidate(self,slot,refusal,blockers,*,first_attempt):
        """Produce a fresh candidate during the current parked handoff only."""
        rt=self.runtime
        if (slot.phase!='WAIT_CONTINUATION_ROUTE' or not slot.continuation_wait.get('after_departure')
                or not rt._handoff_active or slot.requests_started<=1 or len(blockers)!=1
                or refusal['selection']!='start_blocked' or refusal['blockers']!=['peer']
                or rt.servo_team is None):
            return None
        rt._check_continuation_route_wait(slot)
        try:
            clock=self._clock()
            disks=np.asarray(refusal['peer_disks'],dtype=float)
            start=np.asarray(refusal['start'],dtype=float)
            radius=float(refusal['base_radius_m'])
        except (ValueError,KeyError,TypeError):
            return None
        peers=[s.robot for s in rt.slots if s is not slot]
        if (disks.shape!=(len(peers),3) or not np.isfinite(disks).all() or np.any(disks[:,2]<=0)
                or start.shape!=(4,) or not np.isfinite(start).all() or not np.isfinite(radius) or radius<=0):
            return None
        indices=np.flatnonzero(np.linalg.norm(disks[:,:2]-start[:2],axis=1)<=disks[:,2]+radius)
        if len(indices)!=1 or peers[indices[0]]!=blockers[0]:
            return None
        i=int(indices[0])
        others=np.delete(disks,i,axis=0).tolist()
        started=perf_counter()
        evidence=dict(candidate_source='START_OVERLAP_EGRESS',robot=slot.robot,task=slot.binding.task_id,
                      binding=slot.binding.summary(),source=slot.source_ref,clock=list(clock),phase=slot.phase,
                      original=refusal,isolated_robot=peers[i],isolated_disk=disks[i].tolist())
        try:
            search_start=perf_counter()
            path=select(refusal['start'],refusal['goal'],refusal['workpiece_bounds'],others,
                        rt.scenario.route_planner,rt.scenario.coordinate_domain_m)
            evidence['selector_s']=perf_counter()-search_start
            evidence['candidate_path']=path
            if not path['waypoints']:
                evidence['reason']=path['selection']
                return None
            prefix_start=perf_counter()
            poly=egress_prefix(path['waypoints'],disks[i],refusal['base_radius_m'])
            evidence['waypoint_prefix_s']=perf_counter()-prefix_start
            evidence['waypoint_prefix']=poly
            # On the first occurrence retain the full team witness. Subsequent
            # retries cheaply re-evaluate the NEW path and disk before compiling.
            if not poly['passed'] and not first_attempt:
                evidence['reason']=poly['reason']
                return None
            t=perf_counter()
            plan=planar.compile_trajectory(slot.sample,profile=rt.profile.CANDIDATE,robot_id=slot.robot,
                    task_id=slot.binding.task_id,first_route=False,scenario=rt.scenario,
                    peer_footprints=others,**rt._planning_arguments())
            evidence['compile_s']=perf_counter()-t
            evidence['packet_sha256']=plan['metrics']['target_sha256']
            evidence['source_geometry']=dict(B0=plan['B0_xyzw'].tolist(),A0=plan['A0_pose'].tolist(),
                M0=plan['M0'].tolist(),hold=slot.session.transport_q_hold.tolist(),station=plan['station'])
            if plan['point_to_point']['waypoints']!=path['waypoints']:
                raise ValueError('Egress compiler path changed')
            plan['egress']=dict(clock=clock,inputs_sha256=sha256(repr(self.waiting_inputs(slot)).encode()).hexdigest(),
                    disk=disks[i].tolist(),radius=refusal['base_radius_m'],waypoint_prefix=poly,
                    isolated_robot=peers[i],sha256=evidence['packet_sha256'],
                    geometry_sha256=self._compiled_geometry_identity(plan))
            return plan
        except (ValueError,KeyError,TypeError,IndexError,DriveCheckError,FloatingPointError,np.linalg.LinAlgError) as exc:
            evidence['reason']=str(exc)
            return None
        finally:
            rt.event('route_egress_candidate',**evidence,elapsed_s=perf_counter()-started)

    @staticmethod
    def _compiled_geometry_identity(plan):
        digest = sha256()
        for key in ('B0_xyzw', 'A0_pose', 'M0', 'C', 'A'):
            digest.update(np.ascontiguousarray(plan[key]).tobytes())
        return digest.hexdigest()

    def launch(self, slot, actual_plan):
        refinement=actual_plan.get('egress')
        if refinement is not None:
            return self._egress_launch(slot,actual_plan,refinement)
        self._clock()
        side = self._side(slot, actual_plan, task=slot.binding.task_id, scope='actual_launch')
        return self._compare(side, {}, launch=True)

    def _egress_launch(self,slot,plan,refinement):
        rt=self.runtime
        refused=dict(blocker=refinement['isolated_robot'],reason='egress_not_established')
        evidence=dict(robot=slot.robot,task=slot.binding.task_id,clock=list(slot.sample['clock']),
                      binding=slot.binding.summary(),packet_sha256=plan['metrics']['target_sha256'])
        t=perf_counter()
        try:
            if (self._clock()!=tuple(refinement['clock']) or
                    sha256(repr(self.waiting_inputs(slot)).encode()).hexdigest()!=refinement['inputs_sha256'] or
                    evidence['packet_sha256']!=refinement['sha256'] or
                    self._compiled_geometry_identity(plan)!=refinement['geometry_sha256'] or
                    sha256(plan['targets_xyzw'].tobytes()).hexdigest()!=refinement['sha256']):
                evidence['reason']='changed_source_or_reference'
                return refused
            side=self._side(slot,plan,task=slot.binding.task_id,scope='actual_launch')
            side[1]['candidate_source']='START_OVERLAP_EGRESS'
            peers=[]
            conflict=self._compare(side,{},launch=True,checked_peers=peers)
            if conflict:
                evidence['reason']=conflict['reason']
                return conflict
            t_prefix=perf_counter()
            from _cr12_route_compatibility import _midpoints
            current_carrier=slot.sample['carrier']['pose']
            mount=np.linalg.inv(current_carrier)@slot.sample['body_poses']['agv']
            carriers=plan['C']
            mid=_midpoints(np.concatenate((current_carrier[None],carriers[:-1])),carriers)
            # The geometry consumer uses the measured mount. Check its actual
            # midpoint/endpoint centerline in addition to the compiled one.
            mid_end=np.stack(((mid@mount)[:,:2,3],(carriers@mount)[:,:2,3]),axis=1).reshape(-1,2)
            position_error=plan['quantization']['agv_position_bound_including_M0_lever_m']
            fine_prefix=egress_prefix(np.vstack((plan['A0_pose'][:2,3],mid_end)),
                refinement['disk'],refinement['radius'],position_error=position_error)
            prefix=egress_prefix(np.vstack((plan['A0_pose'][:2,3],plan['A'][:,:2,3])),refinement['disk'],
                    refinement['radius'],position_error=plan['quantization']['agv_position_bound_including_M0_lever_m'])
            evidence.update(decoded_prefix=prefix,measured_mount_half_steps=fine_prefix,prefix_s=perf_counter()-t_prefix)
            if not all(row['passed'] for row in (refinement['waypoint_prefix'],prefix,fine_prefix)):
                evidence['reason']='invalid_egress_prefix'
                return refused
            from _cr12_formal_servo import projected_joint
            t_local=perf_counter()
            limit=rt.profile.servo_settings.get('max_velocity_rad_s',.2)
            for (_,a,_),(_,b,_) in combinations(peers,2):
                peer_check=compare_routes(a,b)
                if not peer_check['compatible']:
                    evidence.update(reason='peer_pair_conflict',peer_conflict=peer_check)
                    return refused
            evidence['peer_local']={}
            for peer,envelope,identity in peers:
                ctx=rt.context['robots'][peer.robot]
                hold=np.asarray(identity['q_hold'])
                projected=projected_joint(peer.sample,limit)
                if identity['scope']=='remaining_route':
                    remaining=peer.plan['C'][peer.route_submitted:]
                    checked=transport_geometry(ctx,peer.sample,dict(C=remaining),hold,projected,envelope)
                else:
                    phase=peer.session.phase if peer.session else 'PASSIVE'
                    checked=parked_geometry(ctx,peer.sample,hold,projected,phase)
                evidence['peer_local'][peer.robot]=checked
                if not checked['passed']:
                    evidence.update(reason='peer_geometry',blocker=peer.robot)
                    return refused
            local=transport_geometry(rt.context['robots'][slot.robot],slot.sample,plan,
                    slot.session.transport_q_hold,projected_joint(slot.sample,limit),side[0])
            evidence.update(local=local,local_s=perf_counter()-t_local,envelope_bytes=side[0].nbytes)
            return None if local['passed'] else refused
        except (ValueError,KeyError,TypeError,IndexError,DriveCheckError,FloatingPointError,np.linalg.LinAlgError) as exc:
            evidence['reason']=str(exc)
            return refused
        finally:
            rt.event('route_egress_validation',**evidence,elapsed_s=perf_counter()-t)
