# Hardening survivors: gate_config, gate_outputs, markdown_text

| Mutant | Decision |
|---|---|
| `gate_config.x_read_gate_config__mutmut_8` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_23` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_27` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_29` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_42` | equivalent: typing.cast does nothing at run time |
| `gate_config.x_read_gate_config__mutmut_73` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_74` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_75` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_79` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_81` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_91` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_92` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_93` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_116` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_125` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_126` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_127` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_132` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_144` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_157` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_173` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_186` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_188` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_195` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_197` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_199` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x_read_gate_config__mutmut_206` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__reject_control_characters__mutmut_8` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__path__mutmut_3` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__path__mutmut_7` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__path__mutmut_9` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x__output__mutmut_1` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__output__mutmut_2` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__output__mutmut_8` | not worth a test: only the config path shown in an error message changes; the field is still named |
| `gate_config.x__number__mutmut_2` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__number__mutmut_6` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__integer__mutmut_2` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__integer__mutmut_6` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__integer__mutmut_7` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁMarkdownGateReportRendererǁrender__mutmut_5` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_42` | not worth a test: JSON indentation; consumers parse it |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_44` | not worth a test: JSON indentation; consumers parse it |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_45` | not worth a test: JSON indentation; consumers parse it |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_6` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_7` | not worth a test: the staging name's prefix; mkstemp makes it random and exclusive either way |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_8` | not worth a test: the staging name's .partial suffix only labels a leftover file |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_9` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_10` | not worth a test: the staging name's prefix; mkstemp makes it random and exclusive either way |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_11` | not worth a test: the staging name's .partial suffix only labels a leftover file |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_31` | equivalent: every staged file exists when cleanup runs (appended after mkstemp creates it) |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_32` | equivalent: every staged file exists when cleanup runs (appended after mkstemp creates it) |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_33` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_15` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_27` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_36` | gap: survives on Linux, where UTF-8 is the default; killed on Windows by test_github_files_are_written_as_utf8 (mutant applied by hand) |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_48` | gap: survives on Linux, where UTF-8 is the default; killed on Windows by test_github_files_are_written_as_utf8 (mutant applied by hand) |
| `gate_outputs.xǁGitHubActionsPublisherǁ_line__mutmut_4` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_10` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_11` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_12` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_13` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_14` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_15` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_57` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_61` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_70` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_71` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_72` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_escape_cell__mutmut_73` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_code_span__mutmut_1` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_code_span__mutmut_4` | equivalent: joining the lines of an empty string gives the empty string |
| `markdown_text.x_code_span__mutmut_31` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_code_span__mutmut_33` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_code_span__mutmut_34` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_code_span__mutmut_36` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_code_span__mutmut_38` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_write_report__mutmut_1` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_write_report__mutmut_3` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_write_report__mutmut_5` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.x__settings_lines__mutmut_8` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.x__settings_lines__mutmut_9` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.x__settings_lines__mutmut_18` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.x__settings_lines__mutmut_19` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.x__settings_lines__mutmut_20` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.x__settings_lines__mutmut_21` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_10` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_11` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_14` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_15` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_18` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_19` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_20` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_21` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_22` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_23` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_24` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_25` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_32` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_33` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_34` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_35` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_36` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_37` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_38` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁJsonGateSummaryRendererǁrender__mutmut_39` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁAtomicFileStoreǁreplace_all__mutmut_28` | equivalent: codec names are case-insensitive |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_17` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_18` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_31` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_32` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_40` | equivalent: codec names are case-insensitive |
| `gate_outputs.xǁGitHubActionsPublisherǁpublish__mutmut_52` | equivalent: codec names are case-insensitive |
| `markdown_text.x_one_sided_bounds_note__mutmut_3` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_one_sided_bounds_note__mutmut_4` | gap: killed by tests/test_hardening_edge_cases.py |
| `markdown_text.x_write_report__mutmut_14` | equivalent: codec names are case-insensitive |
| `gate_config.x_read_gate_config__mutmut_5` | equivalent: codec names are case-insensitive |
| `gate_config.x_read_gate_config__mutmut_18` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_33` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_34` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_86` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_87` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_193` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_194` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_204` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x_read_gate_config__mutmut_205` | gap: killed by tests/test_hardening_edge_cases.py |
| `gate_config.x__reject_overlapping_outputs__mutmut_2` | not worth a test: only the name of the other path in the error message changes |
| `gate_config.x__reject_overlapping_outputs__mutmut_3` | not worth a test: only the name of the other path in the error message changes |
| `gate_config.x__reject_overlapping_outputs__mutmut_4` | not worth a test: only the name of the other path in the error message changes |
| `gate_config.x__reject_overlapping_outputs__mutmut_5` | not worth a test: only the name of the other path in the error message changes |
| `gate_config.x__reject_overlapping_outputs__mutmut_6` | not worth a test: only the name of the other path in the error message changes |
| `gate_config.x__reject_overlapping_outputs__mutmut_7` | not worth a test: only the name of the other path in the error message changes |

Summary (131 mutants): gap 99; not worth a test 23; equivalent 9.

Every row was checked against the final full mutmut run with tools/verify.py: each gap is killed there (or, for the encoding rows marked so, killed on Windows by hand), and each timeout row is still caught. "Unreachable in practice" marks a mutant that changes behaviour only on an exact floating-point tie or an input shown unreachable by a sweep; unlike "equivalent", that is evidence, not proof.
