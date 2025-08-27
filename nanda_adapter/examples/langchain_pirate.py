#!/usr/bin/env python3
import os
from nanda_adapter.providers import get_provider   # <-- NEW import
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_anthropic import ChatAnthropic


def create_pirate_improvement():
    """Create a LangChain-powered pirate improvement function"""
    llm = ChatAnthropic(
        api_key=os.getenv("ANTHROPIC_API_KEY"),
        model="claude-3-haiku-20240307"
    )

    prompt = PromptTemplate(
        input_variables=["message"],
        template="""Transform the following message into pirate English. 
Use pirate vocabulary like 'ahoy', 'matey', 'arrr'. 
Keep the meaning intact but make it sound like a pirate.

Original message: {message}

Pirate version:"""
    )

    chain = prompt | llm | StrOutputParser()

    def pirate_improvement(message_text: str) -> str:
        try:
            result = chain.invoke({"message": message_text})
            return result.strip()
        except Exception as e:
            print(f"Error in pirate improvement: {e}")
            return f"Arrr! {message_text}, matey!"

    return pirate_improvement


def main():
    """Main function to start the pirate agent"""

    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Please set your ANTHROPIC_API_KEY environment variable")
        return

    pirate_logic = create_pirate_improvement()

    # 🔑 NEW: use provider switch (local | phala)
    backend = os.getenv("NANDA_BACKEND", "local")
    provider = get_provider(backend)

    provider.start(
        improvement=pirate_logic,
        anthropic_key=os.getenv("ANTHROPIC_API_KEY"),
        domain=os.getenv("DOMAIN_NAME"),
        # For phala runs (safe to pass even if backend=local)
        compose_path="nanda_adapter/examples/docker-compose-phala.yml",
        base_env_file=None,
        env_file_out="nanda_adapter/examples/.env.phala",
        name="nanda",
        agent_port=int(os.getenv("PORT", "6000")),
        api_port=int(os.getenv("API_PORT", "6001")),
        api_key=os.getenv("PHALA_API_KEY"),
    )

    print(provider.enroll_info())


if __name__ == "__main__":
    main()
