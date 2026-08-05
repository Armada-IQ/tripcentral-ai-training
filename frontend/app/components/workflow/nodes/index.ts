import { InputNode } from "./InputNode";
import { ReasoningNode } from "./ReasoningNode";
import { PartitionNode } from "./PartitionNode";
import { RuleNode } from "./RuleNode";
import { OutputNode } from "./OutputNode";

export const nodeTypes = {
  input: InputNode,
  reasoning: ReasoningNode,
  partition: PartitionNode,
  rule: RuleNode,
  output: OutputNode,
};

export { InputNode, ReasoningNode, PartitionNode, RuleNode, OutputNode };
