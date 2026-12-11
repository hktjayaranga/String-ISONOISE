"""Finite GENERATION limits, proposed separately from the 900-second final units."""
import math
import os
import resource

POLICY=dict(schema_version=13,max_concurrent_subjects=1,
    whole_subject_seconds=1500,prepare_seconds=60,build_seconds=180,
    learning_seconds=600,independent_verification_seconds=600,
    compiler_command_seconds=30,clean_generation_seed=17,
    direct_oracle_seconds=2,c_kill_grace_seconds=2,independent_repeats=2,
    address_space_bytes=1536*1024**2,worker_file_bytes=64*1024**2,
    process_limit=4096,cpu_grace_seconds=10,automatic_retry=False,
    c_undefined_behavior_diagnostics='REQUIRE_UBSAN_BOUNDS_SUCCESS_AND_SAME_STDOUT_BEFORE_LABEL',
    c_diagnostic_seconds=2,
    ambiguous_echo_option_policy='REJECT_OPTION_ONLY_INPUT_UNLABELLED',
    limitations='UBSan/repetition are diagnostics, not a proof that all C undefined behaviour is absent; detected or known undefined inputs abort unlabelled',
    final_unit_limits_reused=False)


def validate(policy):
    if policy!=POLICY:raise ValueError('Different generation policy needs a versioned reviewed implementation')


def limits(seconds,policy):
    validate(policy)
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<=0:raise ValueError('Finite worker timeout required')
    from string_isonoise.oracle.trusted_oracle import _guard_parent
    if os.environ.get('STRING_ISONOISE_V9_PARENT_PID'):_guard_parent(int(os.environ['STRING_ISONOISE_V9_PARENT_PID']))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(policy['address_space_bytes'],policy['address_space_bytes']))
    resource.setrlimit(resource.RLIMIT_FSIZE,(policy['worker_file_bytes'],policy['worker_file_bytes']))
    resource.setrlimit(resource.RLIMIT_NPROC,(policy['process_limit'],policy['process_limit']))
    cpu=math.ceil(seconds)+policy['cpu_grace_seconds']
    resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu+1))
