"""Frozen inputs shared by the training supervisor, environment and learner."""
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path

CONFIGS = Path(__file__).parent / "configs"
PILOT = CONFIGS / "cr12_bounded_training_pilot.json"
DEVELOPMENT = CONFIGS / "cr12_bounded_training_10_300.json"


@dataclass(frozen=True)
class TrainingConfig:
    scenario: str
    taskset_sha256: str
    robots: list
    tasks: list
    capacity: list
    horizon: int
    rollout: int
    updates: int
    schedule: int
    seed: int
    mode: str
    checkpoint_input: str | None
    checkpoint_output: str | None
    execution_file: str | None
    append_evidence: bool = False
    checkpoint_interval: int = 1
    purpose: str | None = None
    recording_mode: str = "full"
    carrier_profile: dict | None = None

    pool_file: str | None = None
    pool_sha256: str | None = None
    instance_mode: str = "fixed"
    instance_seed: int = 0
    owned_wall_plan_s: int | None = None
    observation_vnext: bool = False

    @classmethod
    def read(cls, path):
        path = Path(path)
        values = json.loads(path.read_text(encoding="utf8"))
        for key in ("checkpoint_input", "execution_file", "pool_file"):
            if values.get(key):
                values[key] = str((path.parent / values[key]).resolve())
        if isinstance(values.get("carrier_profile"), str):
            values["carrier_profile"]=json.loads((path.parent/values["carrier_profile"]).read_bytes())
        return cls(**values)

    def __post_init__(self):
        from _cr12_lightweight_recording import mode
        mode(self.recording_mode)
        if self.carrier_profile is not None:
            from _cr12_speed_integration import freeze_carrier
            freeze_carrier(self.carrier_profile)
            if self.scenario != "layout-b-training":
                raise ValueError("Carrier profile requires Layout-B training")
        if type(self.append_evidence) is not bool:
            raise ValueError("Append evidence selection must be boolean")
        if type(self.checkpoint_interval) is not int or self.checkpoint_interval < 1:
            raise ValueError("Checkpoint interval must be a positive number of updates")
        m, n = len(self.robots), len(self.tasks)
        if not m or not n or self.robots != [f"cr12_{i}" for i in range(m)] or self.tasks != list(range(n)):
            raise ValueError("Expected ordered CR12 robot and task identities")
        if (len(self.capacity) != 2 or any(type(v) is not int or v <= 0 for v in self.capacity)
                or self.capacity[0] < m or self.capacity[1] < n):
            raise ValueError("Actual identities exceed policy capacity")
        if (any(type(v) is not int or v <= 0 for v in (self.horizon, self.rollout, self.updates, self.schedule))
                or self.horizon % 12 or self.updates > self.schedule):
            raise ValueError("Expected whole D12 horizon and a valid update schedule")
        if self.mode not in ("fresh", "resume") or (self.mode == "resume") != bool(self.checkpoint_input):
            raise ValueError("Resume requires one complete input checkpoint")

    def contract(self, *, frozen=None, episode=None):
        if episode is None:
            episode = (frozen or {}).get("instance_ordinal", 0)
        if self.pool_file:
            from _cr12_surface_instances import materialize
            from _cr12_surface_contract import SurfaceTrainingContract
            from _cr12_layout_b_scenario import load_training_scenario
            if self.scenario!="layout-b-training" or self.execution_file or not self.carrier_profile:
                raise ValueError("Prepared pool needs Layout-B, a Carrier profile and sole ownership of Pair selection")
            if self.carrier_profile != json.loads((CONFIGS/'cr12_carrier_direct_v1.json').read_bytes()):
                raise ValueError("Pool requires its prepared S4 Carrier profile")
            execution=materialize(self.pool_file,range(len(self.robots)),len(self.tasks),
                                  self.instance_seed,episode,self.instance_mode,self.pool_sha256)
            contract=SurfaceTrainingContract(load_training_scenario(execution,self.horizon,self.carrier_profile))
        elif self.scenario == "layout-b-training":
            from _cr12_layout_b_profile import LayoutBTrainingContract
            from _cr12_layout_b_scenario import load_training_scenario
            contract = LayoutBTrainingContract(load_training_scenario(self.execution_file, self.horizon, self.carrier_profile))
        elif self.scenario == "staggered-multidirection-demo" and self.execution_file is None:
            from _cr12_demo_spec import current_contract
            contract = current_contract(self.scenario)
        else:
            raise ValueError("Unknown training scene or unexpected execution file")
        scene = contract.load_scenario()
        if self.owned_wall_plan_s is not None:
            if (not contract.LIMITS.get('soft_resource_wall') or type(self.owned_wall_plan_s) is not int
                    or self.owned_wall_plan_s <= 120):
                raise ValueError("Owned wall plan requires a soft resource contract with room for closeout")
            contract.LIMITS.update(owned_tree_s=self.owned_wall_plan_s, cumulative_tree_s=self.owned_wall_plan_s,
                                   playing_s=self.owned_wall_plan_s-120)
        if (scene.robot_count, scene.task_count) != (len(self.robots), len(self.tasks)):
            raise ValueError("Scene and configured actual identities differ")
        if self.horizon > scene.business_interval_limit:
            raise ValueError("Training horizon exceeds the scene budget")
        taskset = getattr(scene, 'taskset_sha256', None)
        if taskset is None:
            goals = scene.identity()['task_goal_sha256']
            taskset = hashlib.sha256(json.dumps(goals, separators=(',', ':')).encode()).hexdigest()
        if (not self.pool_file or episode==0) and taskset != self.taskset_sha256:
            raise ValueError("Configured taskset identity differs from scene input")
        contract.training_taskset_id = taskset
        contract.observation_vnext = self.observation_vnext
        contract.recording_mode = self.recording_mode
        contract.training_horizon = self.horizon
        if frozen is not None and (frozen['observation_selection'] != self.scenario
                                   or frozen['candidate'] != contract.CANDIDATE
                                   or frozen['scene_contract'] != contract.scene_contract()
                                   or frozen['scenario'] != scene.identity()):
            raise ValueError("Frozen training scene differs from configuration or current inputs")
        return contract

    def record(self):
        values = asdict(self)
        if not self.observation_vnext:
            del values["observation_vnext"]
        if self.owned_wall_plan_s is None:
            del values['owned_wall_plan_s']
        for key, default in (('append_evidence', False), ('checkpoint_interval', 1), ('purpose', None), ('recording_mode', 'full'), ('pool_file',None), ('pool_sha256',None), ('instance_mode','fixed'), ('instance_seed',0), ('carrier_profile', None)):
            if values[key] == default:
                del values[key]
        return values

