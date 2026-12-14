-- Athena table over data/arcos/ARCOS.csv once Terraform has uploaded it.
-- Replace <arcos-bucket> with the arcos name from "terraform output demo_data_buckets".

CREATE DATABASE IF NOT EXISTS arcos_db;

CREATE EXTERNAL TABLE IF NOT EXISTS arcos_db.arcos_data (
  reporter_dea_no       STRING,
  buyer_dea_no          STRING,
  transaction_code      STRING,
  ndc_no                STRING,
  quantity              DOUBLE,
  unit                  STRING,
  action_indicator      STRING,
  order_form_no         STRING,
  correction_no         STRING,
  strength              DOUBLE,
  transaction_date      STRING,
  calc_base_wt_in_gm    DOUBLE,
  dosage_unit           DOUBLE,
  transaction_id        STRING,
  buyer_bus_act         STRING,
  buyer_addl_co_info    STRING,
  buyer_name            STRING,
  buyer_address1        STRING,
  buyer_address2        STRING,
  buyer_city            STRING,
  buyer_state           STRING,
  buyer_zip             STRING,
  buyer_county          STRING,
  reporter_bus_act      STRING,
  reporter_addl_co_info STRING,
  reporter_name         STRING,
  reporter_address1     STRING,
  reporter_address2     STRING,
  reporter_city         STRING,
  reporter_state        STRING,
  reporter_zip          STRING,
  reporter_county       STRING,
  reporter_family       STRING,
  drug_code             STRING,
  drug_name             STRING,
  product_name          STRING,
  ingredient_name       STRING,
  measure               STRING,
  mme_conversion_factor DOUBLE,
  combined_labeler_name STRING,
  revised_company_name  STRING,
  dos_str               DOUBLE
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES (
  'separatorChar' = ',',
  'quoteChar'     = '"',
  'escapeChar'    = '\\'
)
STORED AS TEXTFILE
LOCATION 's3://<arcos-bucket>/'
TBLPROPERTIES (
  'skip.header.line.count'    = '1',
  'use.null.for.invalid.data' = 'true'
);
