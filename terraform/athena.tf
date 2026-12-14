# ---- Athena ---------------------------------------------------------------
# A table over ARCOS.csv, and a separate bucket for query results. Results
# must not go in the data bucket: the table reads every file in it.

resource "aws_s3_bucket" "athena_results" {
  bucket        = "${local.prefix}-athena-results-${local.bucket_suffix}"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "athena_results" {
  bucket = aws_s3_bucket.athena_results.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Query results are only needed while a question is being answered.
resource "aws_s3_bucket_lifecycle_configuration" "athena_results" {
  bucket = aws_s3_bucket.athena_results.id

  rule {
    id     = "expire-results"
    status = "Enabled"

    filter {}

    expiration {
      days = 7
    }
  }
}

locals {
  # Column order matches the header row of ARCOS.csv.
  arcos_columns = [
    ["reporter_dea_no", "string"],
    ["buyer_dea_no", "string"],
    ["transaction_code", "string"],
    ["ndc_no", "string"],
    ["quantity", "double"],
    ["unit", "string"],
    ["action_indicator", "string"],
    ["order_form_no", "string"],
    ["correction_no", "string"],
    ["strength", "double"],
    ["transaction_date", "string"],
    ["calc_base_wt_in_gm", "double"],
    ["dosage_unit", "double"],
    ["transaction_id", "string"],
    ["buyer_bus_act", "string"],
    ["buyer_addl_co_info", "string"],
    ["buyer_name", "string"],
    ["buyer_address1", "string"],
    ["buyer_address2", "string"],
    ["buyer_city", "string"],
    ["buyer_state", "string"],
    ["buyer_zip", "string"],
    ["buyer_county", "string"],
    ["reporter_bus_act", "string"],
    ["reporter_addl_co_info", "string"],
    ["reporter_name", "string"],
    ["reporter_address1", "string"],
    ["reporter_address2", "string"],
    ["reporter_city", "string"],
    ["reporter_state", "string"],
    ["reporter_zip", "string"],
    ["reporter_county", "string"],
    ["reporter_family", "string"],
    ["drug_code", "string"],
    ["drug_name", "string"],
    ["product_name", "string"],
    ["ingredient_name", "string"],
    ["measure", "string"],
    ["mme_conversion_factor", "double"],
    ["combined_labeler_name", "string"],
    ["revised_company_name", "string"],
    ["dos_str", "double"],
  ]
}

# The ARCOS Lambda's prompt names the table arcos_db.arcos_data, so these two
# names are fixed.
resource "aws_glue_catalog_database" "arcos" {
  name = "arcos_db"
}

resource "aws_glue_catalog_table" "arcos" {
  name          = "arcos_data"
  database_name = aws_glue_catalog_database.arcos.name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    EXTERNAL                    = "TRUE"
    "skip.header.line.count"    = "1"
    "use.null.for.invalid.data" = "true"
  }

  storage_descriptor {
    location      = "s3://${aws_s3_bucket.demo_data["arcos"].bucket}/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.serde2.OpenCSVSerde"

      parameters = {
        separatorChar = ","
        quoteChar     = "\""
        escapeChar    = "\\"
      }
    }

    dynamic "columns" {
      for_each = local.arcos_columns

      content {
        name = columns.value[0]
        type = columns.value[1]
      }
    }
  }
}
