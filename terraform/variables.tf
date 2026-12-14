variable "aws_region" {
  description = "AWS region for everything. The Bedrock models below must be enabled in it."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Project name used in resource names and tags."
  type        = string
  default     = "investigaite"
}

variable "environment" {
  description = "Environment name used in resource names and tags. Give each developer sharing an AWS account a different value."
  type        = string
  default     = "dev"
}

variable "model_id" {
  description = "Bedrock model or inference profile ID the Lambda functions use to write SQL and answers."
  type        = string
  default     = "us.anthropic.claude-sonnet-4-6"
}

variable "embedding_model_id" {
  description = "Bedrock embedding model the knowledge bases use."
  type        = string
  default     = "amazon.titan-embed-text-v2:0"
}

variable "embedding_dimensions" {
  description = "Vector size produced by the embedding model."
  type        = number
  default     = 1024
}

variable "lambda_runtime" {
  description = "Python runtime for the Lambda functions."
  type        = string
  default     = "python3.13"
}

variable "arcos_lambda_name" {
  description = "Name of the ARCOS Lambda function. Must match ARCOS_LAMBDA_NAME in the app's .env."
  type        = string
  default     = "arcos-nl-sql-handler"
}

variable "dea6_lambda_name" {
  description = "Name of the DEA-6 Lambda function. Must match DEA6_LAMBDA_NAME in the app's .env."
  type        = string
  default     = "dea6-bedrock-kb-handler"
}

variable "cfr_lambda_name" {
  description = "Name of the CFR Lambda function. The app does not call it."
  type        = string
  default     = "cfr-bedrock-kb-handler"
}
