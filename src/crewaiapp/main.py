#!/usr/bin/env python
import sys
import warnings

from datetime import datetime

from crewaiapp.crew import CrewaiApp

warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")

# This main file is intended to be a way for you to run your
# crew locally, so refrain from adding unnecessary logic into this file.
# Replace with inputs you want to test with, it will automatically
# interpolate any tasks and agents information

def run():
    """
    Run the crew.
    """
    inputs = {
        'topic': 'Medical assistant',
        'doctorNotes': 'Subjective: Patient presents with a sudden onset of disseminated, erythematous, and highly pruritic papules. The patient describes them as "boil-like," though the "random" distribution and intense itching are more characteristic of a hypersensitivity reaction than a localized bacterial infection. A critical diagnostic clue is the recent relocation to a high-density, shared living environment (PG) with suboptimal sanitation. Assessment: The clinical picture strongly suggests insect bite hypersensitivity or an ectoparasitic infestation. Given the environment, the primary differentials are: Cimicid bites (Bed bugs): Often presents as grouped or random itchy welts. Sarcoptic Scabies: Highly likely in shared housing; itching is typically more severe than the physical appearance of the rash. Papular Urticaria: A persistent allergic reaction to environmental bites. Plan: Medical: Start a course of oral antihistamines and a medium-potency topical steroid to control the inflammatory response. Environmental: Advise the patient on strict "search and destroy" protocols for bedding. High-heat treatment for all fabrics is mandatory to break the cycle of re-infestation. Monitoring: Follow up in 7 days. If lesions become pustular or a fever develops, secondary cellulitis must be ruled out.',
        'current_year': str(datetime.now().year)
    }

    try:
        CrewaiApp().crew().kickoff(inputs=inputs)
    except Exception as e:
        raise Exception(f"An error occurred while running the crew: {e}")


def train():
    """
    Train the crew for a given number of iterations.
    """
    inputs = {
        "topic": "AI LLMs",
        'current_year': str(datetime.now().year)
    }
    try:
        CrewaiApp().crew().train(n_iterations=int(sys.argv[1]), filename=sys.argv[2], inputs=inputs)

    except Exception as e:
        raise Exception(f"An error occurred while training the crew: {e}")

def replay():
    """
    Replay the crew execution from a specific task.
    """
    try:
        CrewaiApp().crew().replay(task_id=sys.argv[1])

    except Exception as e:
        raise Exception(f"An error occurred while replaying the crew: {e}")

def test():
    """
    Test the crew execution and returns the results.
    """
    inputs = {
        "topic": "AI LLMs",
        "current_year": str(datetime.now().year)
    }

    try:
        CrewaiApp().crew().test(n_iterations=int(sys.argv[1]), eval_llm=sys.argv[2], inputs=inputs)

    except Exception as e:
        raise Exception(f"An error occurred while testing the crew: {e}")

def run_with_trigger():
    """
    Run the crew with trigger payload.
    """
    import json

    if len(sys.argv) < 2:
        raise Exception("No trigger payload provided. Please provide JSON payload as argument.")

    try:
        trigger_payload = json.loads(sys.argv[1])
    except json.JSONDecodeError:
        raise Exception("Invalid JSON payload provided as argument")

    inputs = {
        "crewai_trigger_payload": trigger_payload,
        "topic": "",
        "current_year": ""
    }

    try:
        result = CrewaiApp().crew().kickoff(inputs=inputs)
        return result
    except Exception as e:
        raise Exception(f"An error occurred while running the crew with trigger: {e}")
