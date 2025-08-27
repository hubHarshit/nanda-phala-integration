from abc import ABC, abstractmethod

class Provider(ABC):
    @abstractmethod
    def start(self, **kwargs) -> None:
        """
        Boot the backend (local server, Phala deploy, etc).

        Expected kwargs for Local:
          - improvement (callable): required by NANDA(...)
          - anthropic_key (str|None)
          - domain (str|None)
          - agent_id (str|None)
          - port (int|None)
          - api_port (int|None)
          - registry (str|None)
          - public_url (str|None)
          - api_url (str|None)
          - cert (str|None)
          - key (str|None)
          - ssl (bool|None)
        """
        raise NotImplementedError

    @abstractmethod
    def enroll_info(self) -> dict:
        """
        Return metadata for UI/CLI like:
          - {"backend": "local"}
          - {"backend": "phala", "enroll_link": "..."}
        """
        raise NotImplementedError
