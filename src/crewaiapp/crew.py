from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from typing import List
# If you want to run a snippet of code before or after the crew starts,
# you can use the @before_kickoff and @after_kickoff decorators
# https://docs.crewai.com/concepts/crews#example-crew-class-with-decorators

@CrewBase
class CrewaiApp():
    """CrewaiApp crew"""

    agents: List[BaseAgent]
    tasks: List[Task]

    # Learn more about YAML configuration files here:
    # Agents: https://docs.crewai.com/concepts/agents#yaml-configuration-recommended
    # Tasks: https://docs.crewai.com/concepts/tasks#yaml-configuration-recommended
    
    # If you would like to add tools to your agents, you can learn more about it here:
    # https://docs.crewai.com/concepts/agents#agent-tools
    @agent
    def medical_documentation_parser(self) -> Agent:
        return Agent(
            config=self.agents_config['medical_documentation_parser'], # type: ignore[index]
            verbose=True
        )

    @agent
    def medical_coder(self) -> Agent:
        return Agent(
            config=self.agents_config['medical_coder'], # type: ignore[index]
            verbose=True
        )

    @agent
    def medical_logic_validator(self) -> Agent:
        return Agent(
            config=self.agents_config['medical_logic_validator'], # type: ignore[index]
            verbose=True
        )

    @agent
    def insurance_policy_analyzer(self) -> Agent:
        return Agent(
            config=self.agents_config['insurance_policy_analyzer'], # type: ignore[index]
            verbose=True
        )

    @agent
    def compliance_report_generator(self) -> Agent:
        return Agent(
            config=self.agents_config['compliance_report_generator'], # type: ignore[index]
            verbose=True
        )

    # To learn more about structured task outputs,
    # task dependencies, and task callbacks, check out the documentation:
    # https://docs.crewai.com/concepts/tasks#overview-of-a-task
    @task
    def parse_raw_medical_documentation(self) -> Task:
        return Task(
            config=self.tasks_config['parse_raw_medical_documentation'], # type: ignore[index]
            output_file='a1_report.md'
        )

    @task
    def generate_fhir_and_medical_codes(self) -> Task:
        return Task(
            config=self.tasks_config['generate_fhir_and_medical_codes'], # type: ignore[index]
            output_file='a2_report.md'
        )

    @task
    def validate_medical_logic_and_necessity(self) -> Task:
        return Task(
            config=self.tasks_config['validate_medical_logic_and_necessity'], # type: ignore[index]
            output_file='a3_report.md'
        )

    @task
    def analyze_insurance_policy_coverage(self) -> Task:
        return Task(
            config=self.tasks_config['analyze_insurance_policy_coverage'], # type: ignore[index]
        )

    @task
    def generate_final_compliance_report(self) -> Task:
        return Task(
            config=self.tasks_config['generate_final_compliance_report'], # type: ignore[index]
            output_file='a5_report.md'
        )

    @crew
    def crew(self) -> Crew:
        """Creates the CrewaiApp crew"""
        # To learn how to add knowledge sources to your crew, check out the documentation:
        # https://docs.crewai.com/concepts/knowledge#what-is-knowledge

        return Crew(
            agents=self.agents, # Automatically created by the @agent decorator
            tasks=self.tasks, # Automatically created by the @task decorator
            process=Process.sequential,
            verbose=True,
            # process=Process.hierarchical, # In case you wanna use that instead https://docs.crewai.com/how-to/Hierarchical/
        )
