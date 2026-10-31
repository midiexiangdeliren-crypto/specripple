# T4 隐藏验收 → 规格条款

| 隐藏测试 | 规格 |
| --- | --- |
| bom_and_crlf | R1 |
| quoted_comma_in_id | R1 |
| quoted_newline_in_id | R1 |
| blank_lines_are_skipped | R1 |
| invalid_files_report_the_record_line (7 cases) | R1/R2 |
| duplicate_line_points_at_the_second_record | R2 |
| duplicates_are_detected_after_unquoting | R2 |
| ids_are_case_sensitive | R2 |
| import_file_writes_one_json_per_invoice | R3 |
| import_file_is_atomic_on_parse_errors | R3 |
| import_file_does_not_create_out_dir_on_parse_error | R3 |

合计 17 个测试用例。
