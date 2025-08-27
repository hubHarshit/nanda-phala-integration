#!/usr/bin/env python3
import os, argparse, importlib
from typing import Callable, Optional
from nanda_adapter.providers import get_provider

def _load_improvement(spec: Optional[str]) -> Callable[[str], str]:
    """
    Accepts 'module.submodule:factory_or_func'.
    If omitted, defaults to the pirate demo's create_pirate_improvement().
    """
    if not spec:
        from nanda_adapter.examples.langchain_pirate import create_pirate_improvement
        return create_pirate_improvement()
    if ":" not in spec:
        raise ValueError("--improvement must be 'module.submodule:factory_or_func'")
    mod_name, obj_name = spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    obj = getattr(mod, obj_name)
    # zero-arg factory -> returns callable; otherwise assume callable(message)->str
    try:
        candidate = obj()
        if callable(candidate): return candidate
    except TypeError:
        pass
    if callable(obj): return obj
    raise TypeError(f"{spec} is not callable")

def main():
    p = argparse.ArgumentParser(
        description="NANDA Agent runner (backends: local | phala)"
    )
    p.add_argument("--backend", choices=["local","phala"],
                   default=os.getenv("NANDA_BACKEND","local"),
                   help="Select runtime backend (default: env NANDA_BACKEND or local)")
    p.add_argument("--improvement",
                   help="Improvement spec 'module:object'. "
                        "Default: nanda_adapter.examples.langchain_pirate:create_pirate_improvement")
    # Common / local
    p.add_argument("--domain", default=os.getenv("DOMAIN_NAME"))
    p.add_argument("--anthropic-key", default=os.getenv("ANTHROPIC_API_KEY"))
    p.add_argument("--agent-id", default=os.getenv("AGENT_ID"))
    p.add_argument("--port", type=int, default=int(os.getenv("PORT","6000")))
    p.add_argument("--api-port", type=int, default=int(os.getenv("API_PORT","6001")))
    p.add_argument("--ssl", action="store_true",
                   default=os.getenv("SSL","false").lower() in ("1","true","yes","y"))
    # Phala
    p.add_argument("--compose-path",
                   default="nanda_adapter/examples/docker-compose-phala.yml")
    p.add_argument("--base-env-file", default=None)
    p.add_argument("--env-file-out",
                   default="nanda_adapter/examples/.env.phala")
    p.add_argument("--name", default="nanda")
    p.add_argument("--phala-api-key", default=os.getenv("PHALA_API_KEY"))
    args = p.parse_args()

    improvement = _load_improvement(args.improvement)
    provider = get_provider(args.backend)

    provider.start(
        improvement=improvement,
        # local/common
        anthropic_key=args.anthropic_key,
        domain=args.domain,
        agent_id=args.agent_id,
        port=args.port,
        api_port=args.api_port,
        ssl=args.ssl,
        # phala
        compose_path=args.compose_path,
        base_env_file=args.base_env_file,
        env_file_out=args.env_file_out,
        name=args.name,
        api_key=args.phala_api_key,
    )

    print(provider.enroll_info())

if __name__ == "__main__":
    main()
