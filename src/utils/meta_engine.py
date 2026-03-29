import os
from typing import Dict, List

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_product_memory() -> str:
    """Loads all markdown files from the product_context directory."""
    context_path = os.path.join(_PROJECT_ROOT, "product_context")
    if not os.path.exists(context_path):
        return "No specific product context available."
    
    memory_blocks = []
    for f in os.listdir(context_path):
        if f.endswith('.md'):
            with open(os.path.join(context_path, f), 'r') as file:
                content = file.read()
                memory_blocks.append(f"### File: {f}\n{content}")
    
    return "\n\n".join(memory_blocks) if memory_blocks else "No product context found."

def load_skills_and_rules() -> str:
    """Loads all rules and skills from the swarm_config directory."""
    config_path = os.path.join(_PROJECT_ROOT, "swarm_config")
    if not os.path.exists(config_path):
        return "No global rules or skills defined."
    
    rules_blocks = ["## Global Rules:"]
    rules_dir = os.path.join(config_path, "rules")
    if os.path.exists(rules_dir):
        for f in os.listdir(rules_dir):
            if f.endswith('.md'):
                with open(os.path.join(rules_dir, f), 'r') as file:
                    rules_blocks.append(file.read())

    skills_blocks = ["## Specialized Skills Available:"]
    skills_dir = os.path.join(config_path, "skills")
    if os.path.exists(skills_dir):
        for f in os.listdir(skills_dir):
            if f.endswith('.md'):
                with open(os.path.join(skills_dir, f), 'r') as file:
                    skills_blocks.append(file.read())
                    
    return "\n\n".join(rules_blocks + skills_blocks)

def get_meta_context() -> str:
    """Synthesizes the complete 'Meta' instruction block for LLMs."""
    memory = load_product_memory()
    meta = load_skills_and_rules()
    
    return f"""
============= SYSTEM META-CONTEXT =============
THE FOLLOWING IS THE PERSISTENT PRODUCT MEMORY AND GLOBAL CONSTRAINTS. 
YOU MUST ADHERE TO ALL RULES AND ALIGN WITH EXISTING PRODUCT STATE.

--- PRODUCT MEMORY (PRD/ADR) ---
{memory}

--- AGENT SKILLS & RULES ---
{meta}
==============================================
"""
