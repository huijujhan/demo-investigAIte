output "dotenv" {
  description = "Contents for the app's .env file. Write it with: terraform output -raw dotenv > ../.env"
  value       = <<-EOT
    AWS_REGION=${var.aws_region}
    ARCOS_LAMBDA_NAME=${aws_lambda_function.this["arcos"].function_name}
    DEA6_LAMBDA_NAME=${aws_lambda_function.this["dea6"].function_name}
    INTENT_MODEL_ID=${var.model_id}
    EXPLAIN_MODEL_ID=${var.model_id}
    REPORT_MODEL_ID=${var.model_id}
  EOT
}

output "lambda_functions" {
  description = "Lambda function names."
  value       = { for key, fn in aws_lambda_function.this : key => fn.function_name }
}

output "knowledge_base_ids" {
  description = "Bedrock knowledge base IDs."
  value       = { for key, kb in aws_bedrockagent_knowledge_base.this : key => kb.id }
}

output "data_source_ids" {
  description = "Knowledge base data source IDs, for checking or re-running a sync."
  value       = { for key, ds in aws_bedrockagent_data_source.this : key => ds.data_source_id }
}

output "demo_data_buckets" {
  description = "Demo data bucket name for each dataset."
  value       = { for name, bucket in aws_s3_bucket.demo_data : name => bucket.bucket }
}

output "athena_results_bucket" {
  description = "Bucket that holds Athena query results."
  value       = aws_s3_bucket.athena_results.bucket
}
