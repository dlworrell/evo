ACLOCAL_AMFLAGS = -I m4

AM_CPPFLAGS = -I$(top_srcdir)/include -I$(top_srcdir)/src \
	-I$(top_srcdir)/tests
AM_CFLAGS = -std=c17 -Wall -Wextra -Wpedantic -Wconversion \
	-Wsign-conversion -Wshadow
if WARNINGS_AS_ERRORS
AM_CFLAGS += -Werror
endif
if SANITIZERS
AM_CFLAGS += -fsanitize=address,undefined -fno-omit-frame-pointer
AM_LDFLAGS = -fsanitize=address,undefined
endif

lib_LTLIBRARIES = libcatalyst_evo.la
libcatalyst_evo_la_SOURCES = \
	src/population.c \
	src/population_storage.c \
	src/population_recycling.c \
	src/population_initialization.c \
	src/population_evaluation.c \
	src/evaluation_workers.c \
	src/selection.c \
	src/crossover.c \
	src/mutation.c \
	src/adaptive_mutation.c \
	src/secure_erasure.c \
	src/parent_pair.c \
	src/child_pair.c \
	src/child_single.c \
	src/child_tail.c \
	src/elite.c \
	src/child_evaluation.c \
	src/generation_advancement.c \
	src/bounded_run.c \
	src/diversity.c \
	src/fitness.c \
	src/statistics.c \
	src/observer.c \
	src/stopping.c \
	src/checkpoint.c \
	src/rng.c
libcatalyst_evo_la_LDFLAGS = -version-info 0:0:0 -no-undefined
libcatalyst_evo_la_LIBADD = -lm $(EVO_THREAD_LIBS)

catalystevoincludedir = $(includedir)/catalyst/evo
catalystevoinclude_HEADERS = include/catalyst/evo/evo.h
noinst_HEADERS = \
	src/internal/population_storage.h \
	src/internal/population_recycling.h \
	src/internal/rng.h \
	src/internal/selection.h \
	src/internal/crossover.h \
	src/internal/mutation.h \
	src/internal/adaptive_mutation.h \
	src/internal/secure_erasure.h \
	src/internal/parent_pair.h \
	src/internal/child_pair.h \
	src/internal/child_single.h \
	src/internal/child_tail.h \
	src/internal/elite.h \
	src/internal/population_evaluation.h \
	src/internal/evaluation_workers.h \
	src/internal/fitness.h \
	src/internal/child_evaluation.h \
	src/internal/generation_advancement.h \
	src/internal/bounded_run.h \
	src/internal/batch_evaluation.h \
	src/internal/run_batch.h \
	src/internal/diversity.h \
	src/internal/statistics.h \
	src/internal/observer.h \
	src/internal/stopping.h \
	src/internal/run_state.h \
	src/internal/checkpoint.h \
	src/internal/result_storage.h \
	src/internal/project_runtime.h \
	src/internal/project_provider.h \
	src/internal/project_provider_probe.h \
	src/internal/project_provider_sandbox.h \
	src/internal/project_provider_adapters.h \
	src/internal/project_provider_async.h \
	src/internal/project_provider_clang.h \
	src/internal/project_provider_clang_ast.h \
	src/internal/project_provider_clang_ast_authority.h \
	src/internal/project_json.h \
	src/internal/project_fingerprint.h \
	src/internal/project_manifest.h \
	src/internal/project_compilation_database.h \
	src/internal/project_ingestion.h \
	src/internal/project_baseline_owner.h \
	src/internal/project_snapshot.h \
	src/internal/project_evidence.h \
	src/internal/project_analysis.h \
	src/internal/project_analysis_owner.h \
	src/internal/project_analysis_model.h \
	src/internal/project_analysis_evidence.h \
	src/internal/project_recipe.h \
	src/internal/project_recipe_owner.h \
	src/internal/project_recipe_model.h \
	src/internal/project_recipe_encoding.h \
	src/internal/project_transformation.h \
	src/internal/project_transformation_owner.h \
	src/internal/project_transformation_catalogue.h \
	src/internal/project_transformation_model.h \
	src/internal/project_transformation_evidence.h \
	src/internal/project_candidate.h \
	src/internal/project_candidate_owner.h \
	src/internal/project_candidate_internal.h \
	src/internal/project_assurance.h \
	src/internal/project_assurance_owner.h \
	src/internal/project_assurance_internal.h \
	src/internal/project_measurement.h \
	src/internal/project_measurement_owner.h \
	src/internal/project_measurement_internal.h \
	src/internal/project_search.h \
	src/internal/project_search_owner.h \
	src/internal/project_search_internal.h \
	src/internal/project_search_orchestration.h \
	src/internal/project_search_orchestration_trace.h \
	src/internal/project_orchestration.h \
	src/internal/project_orchestration_owner.h \
	src/internal/project_orchestration_internal.h \
	src/internal/project_orchestration_checkpoint.h \
	src/internal/project_command.h \
	tests/research/seed_schedule_research.h

noinst_LTLIBRARIES = \
	libevo_seed_schedule_research.la \
	libevo_project_foundation.la
libevo_seed_schedule_research_la_SOURCES = \
	tests/research/seed_schedule_research.c
libevo_seed_schedule_research_la_LIBADD = libcatalyst_evo.la

libevo_project_foundation_la_SOURCES = \
	src/project_runtime.c \
	src/project_provider.c \
	src/project_provider_probe.c \
	src/project_provider_sandbox.c \
	src/project_provider_adapters.c \
	src/project_provider_async.c \
	src/project_provider_clang.c \
	src/project_provider_clang_ast.c \
	src/project_provider_clang_ast_authority.c \
	src/project_json.c \
	src/project_fingerprint.c \
	src/project_manifest.c \
	src/project_compilation_database.c \
	src/project_snapshot.c \
	src/project_evidence.c \
	src/project_ingestion.c \
	src/project_analysis_model.c \
	src/project_analysis_evidence.c \
	src/project_analysis.c \
	src/project_recipe_model.c \
	src/project_recipe_encoding.c \
	src/project_recipe.c \
	src/project_transformation_catalogue.c \
	src/project_transformation_model.c \
	src/project_transformation_evidence.c \
	src/project_transformation.c \
	src/project_candidate_runtime.c \
	src/project_candidate_model.c \
	src/project_candidate_patch.c \
	src/project_candidate.c \
	src/project_assurance_model.c \
	src/project_assurance_runtime.c \
	src/project_assurance.c \
	src/project_measurement_model.c \
	src/project_measurement_runtime.c \
	src/project_measurement.c \
	src/project_search_model.c \
	src/project_search_runtime.c \
	src/project_search.c \
	src/project_search_orchestration_trace.c \
	src/project_orchestration_model.c \
	src/project_orchestration_runtime.c \
	src/project_orchestration.c \
	src/project_orchestration_checkpoint.c \
	src/project_command.c \
	src/product_cli.c \
	src/product_paths.c \
	src/product_execution.c \
	src/product_report.c \
	src/product_bundle.c \
	src/product_evaluation.c \
	src/product_evidence.c \
	src/product_evolution.c
libevo_project_foundation_la_CPPFLAGS = $(AM_CPPFLAGS) \
	-DEVO_PRODUCT_VERSION=\"$(EVO_PRODUCT_VERSION)\"
libevo_project_foundation_la_LIBADD = libcatalyst_evo.la -lm

bin_PROGRAMS = evo
evo_SOURCES = src/product_main.c
evo_LDADD = libevo_project_foundation.la
evo_LDFLAGS = -static-libtool-libs

noinst_HEADERS += \
	src/internal/product_bundle.h \
	src/internal/product_cli.h \
	src/internal/product_evaluation.h \
	src/internal/product_evidence.h \
	src/internal/product_session.h

check_PROGRAMS = \
	tests/evo_smoke_test \
	tests/evo_core_abi_test \
	tests/evo_lifecycle_test \
	tests/evo_population_storage_test \
	tests/evo_population_recycling_test \
	tests/evo_rng_test \
	tests/evo_population_initialization_test \
	tests/evo_population_evaluation_test \
	tests/evo_evaluation_workers_test \
	tests/evo_fitness_test \
	tests/evo_selection_test \
	tests/evo_crossover_test \
	tests/evo_mutation_test \
	tests/evo_adaptive_mutation_test \
	tests/evo_child_population_test \
	tests/evo_parent_pair_test \
	tests/evo_child_pair_test \
	tests/evo_child_tail_test \
	tests/evo_elite_test \
	tests/evo_child_evaluation_test \
	tests/evo_generation_advancement_test \
	tests/evo_bounded_run_test \
	tests/evo_statistics_test \
	tests/evo_diversity_test \
	tests/evo_observer_test \
	tests/evo_application_stop_test \
	tests/evo_stopping_test \
	tests/evo_checkpoint_test \
	tests/evo_checkpoint_fuzz_test \
	tests/evo_seed_schedule_research_test \
	tests/evo_seed_schedule_experiment \
	tests/evo_project_ingestion_test \
	tests/evo_project_analysis_test \
	tests/evo_project_recipe_test \
	tests/evo_project_transformation_test \
	tests/evo_project_candidate_test \
	tests/evo_project_assurance_test \
	tests/evo_project_measurement_test \
	tests/evo_project_search_test \
	tests/evo_project_orchestration_test \
	tests/evo_project_orchestration_checkpoint_test \
	tests/evo_project_orchestration_resume_test \
	tests/evo_project_command_test \
	tests/evo_project_provider_test \
	tests/evo_project_provider_async_test \
	tests/evo_project_provider_sandbox_test \
	tests/evo_project_provider_clang_test \
	tests/evo_project_provider_clang_ast_test \
	benchmarks/evo_core_benchmark \
	tests/evo_secure_erasure_test \
	tests/evo_allocation_failure_test
TESTS = $(check_PROGRAMS)

check_PROGRAMS += tests/evo_product_cli_test
tests_evo_product_cli_test_SOURCES = tests/product_cli_test.c
tests_evo_product_cli_test_LDADD = libevo_project_foundation.la

tests_evo_smoke_test_SOURCES = tests/smoke_test.c
tests_evo_smoke_test_LDADD = libcatalyst_evo.la -lm

tests_evo_core_abi_test_SOURCES = tests/core_abi_test.c
tests_evo_core_abi_test_LDADD = libcatalyst_evo.la -lm

tests_evo_lifecycle_test_SOURCES = tests/evo_lifecycle_test.c
tests_evo_lifecycle_test_LDADD = libcatalyst_evo.la -lm

tests_evo_population_storage_test_SOURCES = \
	tests/population_storage_test.c
tests_evo_population_storage_test_LDADD = libcatalyst_evo.la -lm

tests_evo_population_recycling_test_SOURCES = \
	tests/population_recycling_test.c
tests_evo_population_recycling_test_LDADD = libcatalyst_evo.la -lm

tests_evo_rng_test_SOURCES = tests/rng_test.c
tests_evo_rng_test_LDADD = libcatalyst_evo.la -lm

tests_evo_population_initialization_test_SOURCES = \
	tests/population_initialization_test.c
tests_evo_population_initialization_test_LDADD = libcatalyst_evo.la -lm

tests_evo_population_evaluation_test_SOURCES = \
	tests/population_evaluation_test.c
tests_evo_population_evaluation_test_LDADD = libcatalyst_evo.la -lm

tests_evo_evaluation_workers_test_SOURCES = \
	tests/evaluation_workers_test.c
tests_evo_evaluation_workers_test_LDADD = libcatalyst_evo.la -lm

tests_evo_fitness_test_SOURCES = tests/fitness_test.c
tests_evo_fitness_test_LDADD = libcatalyst_evo.la -lm

tests_evo_selection_test_SOURCES = tests/selection_test.c
tests_evo_selection_test_LDADD = libcatalyst_evo.la -lm

tests_evo_crossover_test_SOURCES = tests/crossover_test.c
tests_evo_crossover_test_LDADD = libcatalyst_evo.la -lm

tests_evo_mutation_test_SOURCES = tests/mutation_test.c
tests_evo_mutation_test_LDADD = libcatalyst_evo.la -lm

tests_evo_adaptive_mutation_test_SOURCES = \
	tests/adaptive_mutation_test.c
tests_evo_adaptive_mutation_test_LDADD = libcatalyst_evo.la -lm

tests_evo_child_population_test_SOURCES = \
	tests/child_population_test.c
tests_evo_child_population_test_LDADD = libcatalyst_evo.la -lm

tests_evo_parent_pair_test_SOURCES = tests/parent_pair_test.c
tests_evo_parent_pair_test_LDADD = libcatalyst_evo.la -lm

tests_evo_child_pair_test_SOURCES = tests/child_pair_test.c
tests_evo_child_pair_test_LDADD = libcatalyst_evo.la -lm

tests_evo_child_tail_test_SOURCES = tests/child_tail_test.c
tests_evo_child_tail_test_LDADD = libcatalyst_evo.la -lm

tests_evo_elite_test_SOURCES = tests/elite_test.c
tests_evo_elite_test_LDADD = libcatalyst_evo.la -lm

tests_evo_child_evaluation_test_SOURCES = \
	tests/child_evaluation_test.c
tests_evo_child_evaluation_test_LDADD = libcatalyst_evo.la -lm

tests_evo_generation_advancement_test_SOURCES = \
	tests/generation_advancement_test.c
tests_evo_generation_advancement_test_LDADD = libcatalyst_evo.la -lm

tests_evo_bounded_run_test_SOURCES = tests/bounded_run_test.c
tests_evo_bounded_run_test_LDADD = libcatalyst_evo.la -lm

tests_evo_statistics_test_SOURCES = tests/statistics_test.c
tests_evo_statistics_test_LDADD = libcatalyst_evo.la -lm

tests_evo_diversity_test_SOURCES = tests/diversity_test.c
tests_evo_diversity_test_LDADD = libcatalyst_evo.la -lm

tests_evo_observer_test_SOURCES = tests/observer_test.c
tests_evo_observer_test_LDADD = libcatalyst_evo.la -lm

tests_evo_application_stop_test_SOURCES = tests/application_stop_test.c
tests_evo_application_stop_test_LDADD = libcatalyst_evo.la -lm

tests_evo_stopping_test_SOURCES = tests/stopping_test.c
tests_evo_stopping_test_LDADD = libcatalyst_evo.la -lm

tests_evo_checkpoint_test_SOURCES = tests/checkpoint_test.c
tests_evo_checkpoint_test_LDADD = libcatalyst_evo.la -lm

tests_evo_checkpoint_fuzz_test_SOURCES = tests/checkpoint_fuzz_test.c
tests_evo_checkpoint_fuzz_test_LDADD = libcatalyst_evo.la -lm

tests_evo_seed_schedule_research_test_SOURCES = \
	tests/seed_schedule_research_test.c
tests_evo_seed_schedule_research_test_LDADD = \
	libevo_seed_schedule_research.la libcatalyst_evo.la -lm

tests_evo_seed_schedule_experiment_SOURCES = \
	tests/seed_schedule_experiment.c
tests_evo_seed_schedule_experiment_LDADD = \
	libevo_seed_schedule_research.la libcatalyst_evo.la -lm

tests_evo_project_ingestion_test_SOURCES = \
	tests/project_ingestion_test.c
tests_evo_project_ingestion_test_CPPFLAGS = \
	$(AM_CPPFLAGS) -DEVO_TEST_SOURCE_DIR=\"$(abs_srcdir)\"
tests_evo_project_ingestion_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_analysis_test_SOURCES = \
	tests/project_analysis_test.c
tests_evo_project_analysis_test_CPPFLAGS = \
	$(AM_CPPFLAGS) -DEVO_TEST_SOURCE_DIR=\"$(abs_srcdir)\"
tests_evo_project_analysis_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_recipe_test_SOURCES = \
	tests/project_recipe_test.c
tests_evo_project_recipe_test_CPPFLAGS = \
	$(AM_CPPFLAGS) -DEVO_TEST_SOURCE_DIR=\"$(abs_srcdir)\"
tests_evo_project_recipe_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_transformation_test_SOURCES = \
	tests/project_transformation_test.c
tests_evo_project_transformation_test_CPPFLAGS = \
	$(AM_CPPFLAGS) -DEVO_TEST_SOURCE_DIR=\"$(abs_srcdir)\"
tests_evo_project_transformation_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_candidate_test_SOURCES = \
	tests/project_candidate_test.c
tests_evo_project_candidate_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_assurance_test_SOURCES = \
	tests/project_assurance_test.c
tests_evo_project_assurance_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_measurement_test_SOURCES = \
	tests/project_measurement_test.c
tests_evo_project_measurement_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_search_test_SOURCES = \
	tests/project_search_test.c
tests_evo_project_search_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_orchestration_test_SOURCES = \
	tests/project_orchestration_test.c
tests_evo_project_orchestration_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_orchestration_checkpoint_test_SOURCES = \
	tests/project_orchestration_checkpoint_test.c
tests_evo_project_orchestration_checkpoint_test_LDADD = \
	libevo_project_foundation.la


tests_evo_project_orchestration_resume_test_SOURCES = \
	tests/project_orchestration_resume_test.c
tests_evo_project_orchestration_resume_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_command_test_SOURCES = tests/project_command_test.c
tests_evo_project_command_test_LDADD = libevo_project_foundation.la

tests_evo_project_provider_test_SOURCES = \
	tests/project_provider_test.c
tests_evo_project_provider_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_provider_async_test_SOURCES = \
	tests/project_provider_async_test.c
tests_evo_project_provider_async_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_provider_sandbox_test_SOURCES = \
	tests/project_provider_sandbox_test.c
tests_evo_project_provider_sandbox_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_provider_clang_test_SOURCES = \
	tests/project_provider_clang_test.c
tests_evo_project_provider_clang_test_LDADD = \
	libevo_project_foundation.la

tests_evo_project_provider_clang_ast_test_SOURCES = \
	tests/project_provider_clang_ast_test.c
tests_evo_project_provider_clang_ast_test_LDADD = \
	libevo_project_foundation.la

benchmarks_evo_core_benchmark_SOURCES = benchmarks/core_benchmark.c
benchmarks_evo_core_benchmark_LDADD = libcatalyst_evo.la -lm
benchmarks_evo_core_benchmark_CPPFLAGS = \
	$(AM_CPPFLAGS) \
	-DEVO_BENCHMARK_COMMIT=\"0000000000000000000000000000000000000000\" \
	-DEVO_BENCHMARK_LINKER_ID=\"autotools-default\" \
	-DEVO_BENCHMARK_BUILD_FRONTEND=\"autotools\" \
	-DEVO_BENCHMARK_BUILD_PROFILE=\"c17\"

tests_evo_secure_erasure_test_SOURCES = \
	tests/secure_erasure_test.c
tests_evo_secure_erasure_test_LDADD = libcatalyst_evo.la -lm
tests_evo_secure_erasure_test_LDFLAGS = \
	-Wl,--wrap=calloc -Wl,--wrap=free \
	-Wl,--wrap=evo_secure_erase

tests_evo_allocation_failure_test_SOURCES = \
	tests/allocation_failure_test.c
tests_evo_allocation_failure_test_LDADD = libcatalyst_evo.la -lm
tests_evo_allocation_failure_test_LDFLAGS = \
	-Wl,--wrap=calloc -Wl,--wrap=free

pkgconfigdir = $(libdir)/pkgconfig
pkgconfig_DATA = catalyst-evo.pc

BENCHMARK_OUTPUT_DIR = $(abs_builddir)/benchmark-results
BENCHMARK_SMOKE_JSON = $(BENCHMARK_OUTPUT_DIR)/EVO-CORE-001-smoke.json
BENCHMARK_SMOKE_MARKDOWN = $(BENCHMARK_OUTPUT_DIR)/EVO-CORE-001-smoke.md
BENCHMARK_EXTENDED_JSON = \
	$(BENCHMARK_OUTPUT_DIR)/EVO-CORE-001-extended.json
BENCHMARK_EXTENDED_MARKDOWN = \
	$(BENCHMARK_OUTPUT_DIR)/EVO-CORE-001-extended.md

.PHONY: benchmark-smoke benchmark-extended
benchmark-smoke: benchmarks/evo_core_benchmark
	$(MKDIR_P) "$(BENCHMARK_OUTPUT_DIR)"
	python3 "$(abs_srcdir)/benchmarks/validate_core_benchmark.py" \
		--program "$(abs_builddir)/benchmarks/evo_core_benchmark" \
		--tier smoke \
		--commit "$${EVO_BENCHMARK_COMMIT:-local-tree}" \
		--linker "$(LD)" \
		--json "$(BENCHMARK_SMOKE_JSON)" \
		--markdown "$(BENCHMARK_SMOKE_MARKDOWN)"

benchmark-extended: benchmarks/evo_core_benchmark
	$(MKDIR_P) "$(BENCHMARK_OUTPUT_DIR)"
	python3 "$(abs_srcdir)/benchmarks/validate_core_benchmark.py" \
		--program "$(abs_builddir)/benchmarks/evo_core_benchmark" \
		--tier extended \
		--commit "$${EVO_BENCHMARK_COMMIT:-local-tree}" \
		--linker "$(LD)" \
		--json "$(BENCHMARK_EXTENDED_JSON)" \
		--markdown "$(BENCHMARK_EXTENDED_MARKDOWN)"

CLEANFILES = \
	benchmark-results/EVO-CORE-001-smoke.json \
	benchmark-results/EVO-CORE-001-smoke.md \
	benchmark-results/EVO-CORE-001-extended.json \
	benchmark-results/EVO-CORE-001-extended.md

EXTRA_DIST = \
	.aems/aes-bld-001.json \
	.aems/aes-bld-001-waivers.json \
	.clang-tidy \
	.github/workflows/aes-bld-001.yml \
	.github/workflows/reference-adapters.yml \
	.github/workflows/project-ingestion.yml \
	.github/workflows/project-analysis.yml \
	.github/workflows/project-recipe.yml \
	.github/workflows/project-transformation.yml \
	.github/workflows/project-candidate.yml \
	.github/workflows/project-assurance.yml \
	.github/workflows/project-measurement.yml \
	.github/workflows/production-providers.yml \
	.github/workflows/production-provider-async.yml \
	docs/engineering/ci/standalone.yml \
	.github/workflows/standalone.yml \
	scripts/package_standalone.py \
	tests/test_standalone_package.py \
	CMakeLists.txt \
	CMakePresets.json \
	benchmarks/CMakeLists.txt \
	benchmarks/README.md \
	benchmarks/evo-core-benchmark-v1.schema.json \
	benchmarks/validate_core_benchmark.py \
	catalyst-evo.pc.in \
	consumer/consumer.c \
	docs/adr/ADR-0034-reference-consumer-adapters.md \
	docs/adr/ADR-0035-immutable-project-ingestion-and-baselines.md \
	docs/adr/ADR-0036-clang-llvm-analysis-and-hotspot-model.md \
	docs/adr/ADR-0037-versioned-source-transformation-recipes.md \
	docs/adr/ADR-0038-ast-aware-c-transformation-catalogue.md \
	docs/adr/ADR-0039-isolated-candidate-materialization.md \
	docs/adr/ADR-0040-isolated-candidate-correctness-gates.md \
	docs/adr/ADR-0041-reproducible-candidate-performance-fitness.md \
	docs/adr/ADR-0044-built-in-production-providers.md \
	docs/schemas/evo-project-manifest-v1.schema.json \
	docs/schemas/evo-project-baseline-v1.schema.json \
	docs/schemas/evo-project-analysis-v1.schema.json \
	docs/schemas/evo-project-recipe-v1.schema.json \
	docs/schemas/evo-c-transformation-catalogue-v1.schema.json \
	docs/schemas/evo-c-transformation-application-v1.schema.json \
	docs/schemas/evo-project-candidate-v1.schema.json \
	docs/schemas/evo-project-assurance-v1.schema.json \
	docs/schemas/evo-project-measurement-v1.schema.json \
	examples/CMakeLists.txt \
	examples/Makefile \
	examples/README.md \
	examples/common/reference_adapter.h \
	examples/compiler/README.md \
	examples/compiler/compiler_options.c \
	examples/fpga-placement/README.md \
	examples/fpga-placement/fpga_placement.c \
	examples/reference-adapters-v1.golden.json \
	examples/reference-adapters-v1.schema.json \
	examples/repository-scoring/README.md \
	examples/repository-scoring/repository_scoring.c \
	examples/scheduler/README.md \
	examples/scheduler/scheduler_tuning.c \
	examples/validate_reference_adapters.py \
	docs/engineering/AES-BLD-001-toolchain-profile.md \
	docs/engineering/reports/EVO-HRA-006-reference-adapter-audit.md \
	docs/engineering/reports/EVO-HRA-007-project-ingestion-audit.md \
	docs/engineering/reports/EVO-HRA-008-project-analysis-audit.md \
	docs/engineering/reports/EVO-HRA-009-project-recipe-audit.md \
	docs/engineering/reports/EVO-HRA-010-c-transformation-catalogue-audit.md \
	docs/engineering/reports/EVO-HRA-011-candidate-materialization-audit.md \
	docs/engineering/reports/EVO-HRA-012-candidate-correctness-gates-audit.md \
	docs/engineering/reports/EVO-HRA-013-candidate-performance-fitness-audit.md \
	docs/adr/ADR-0045-product-command-contract.md \
	docs/adr/ADR-0047-standalone-cli-development-boundary.md \
	docs/adr/ADR-0050-installed-evolution-and-evidence-bundle.md \
	docs/guides/standalone-cli.md \
	docs/specs/EVO-002A-product-command-provider-addendum.md \
	docs/specs/EVO-003-product-command-contract.md \
	docs/engineering/reports/EVO-HRA-016-product-command-audit.md \
	docs/schemas/evo-evaluation-journal-v1.schema.json \
	docs/schemas/evo-evidence-bundle-v1.schema.json \
	docs/schemas/evo-evolution-summary-v1.schema.json \
	docs/schemas/evo-replay-evidence-v1.schema.json \
	docs/schemas/evo-command-analyze-v1.schema.json \
	docs/schemas/evo-command-evolve-v1.schema.json \
	docs/schemas/evo-command-replay-v1.schema.json \
	docs/schemas/evo-command-report-v1.schema.json \
	tests/test_product_command_schemas.py \
	tests/test_standalone_cli.py \
	tests/test_standalone_evolution.py \
	tests/project_candidate.cmake \
	tests/validate_project_ingestion.py \
	tests/validate_project_analysis.py \
	tests/validate_project_recipe.py \
	tests/validate_project_transformation.py \
	tests/validate_project_candidate.py \
	tests/validate_project_assurance.py \
	tests/validate_project_measurement.py \
	tests/fixtures/oracle-c.manifest.json \
	tests/fixtures/oracle-c/CMakeLists.txt \
	tests/fixtures/oracle-c/compile_commands.json \
	tests/fixtures/oracle-c/digest.c \
	tests/fixtures/oracle-c/digest.h \
	tests/fixtures/oracle-c/main.c \
	tests/fixtures/representative-c.manifest.json \
	tests/fixtures/representative-c/CMakeLists.txt \
	tests/fixtures/representative-c/README.md \
	tests/fixtures/representative-c/UNLICENSE \
	tests/fixtures/representative-c/compile_commands.json \
	tests/fixtures/representative-c/helper.h \
	tests/fixtures/representative-c/model.h \
	tests/fixtures/representative-c/parts.h \
	tests/fixtures/representative-c/wire_lookup.c \
	tests/fixtures/representative-c/wire_pins.c \
	tests/fixtures/project-analysis/golden-v1.json \
	tests/fixtures/project-recipe/golden-v1.json \
	tests/fixtures/project-transformation/catalogue-golden-v1.json \
	tests/fixtures/project-transformation/application-golden-v1.json \
	tests/fixtures/project-transformation/before.c \
	tests/fixtures/project-transformation/after.c \
	tests/fixtures/project-ingestion/golden-v1.json \
	tests/fixtures/project-ingestion/cmake/manifest.json \
	tests/fixtures/project-ingestion/cmake/manifest-reordered.json \
	tests/fixtures/project-ingestion/cmake/project/CMakeLists.txt \
	tests/fixtures/project-ingestion/cmake/project/compile_commands.json \
	tests/fixtures/project-ingestion/cmake/project/bad_compile_commands.json \
	tests/fixtures/project-ingestion/cmake/project/include/value.h \
	tests/fixtures/project-ingestion/cmake/project/src/value.c \
	tests/fixtures/project-ingestion/cmake/project/tests/value_test.c \
	tests/fixtures/project-ingestion/cmake/project/tests/value_benchmark.c \
	tests/fixtures/project-ingestion/autotools/manifest.json \
	tests/fixtures/project-ingestion/autotools/project/Makefile.am \
	tests/fixtures/project-ingestion/autotools/project/configure.ac \
	tests/fixtures/project-ingestion/autotools/project/compile_commands.json \
	tests/fixtures/project-ingestion/autotools/project/include/value.h \
	tests/fixtures/project-ingestion/autotools/project/src/value.c \
	tests/fixtures/project-ingestion/autotools/project/tests/value_test.c \
	tests/fixtures/project-ingestion/autotools/project/tests/value_benchmark.c \
	tests/fuzz/checkpoint_fuzz.c \
	docs/adr/ADR-0000-catylist-code-of-conduct.md \
	docs/adr/ADR-0001-library-boundary-and-build-system.md \
	docs/adr/ADR-0002-deterministic-rng-and-population-initialization.md \
	docs/adr/ADR-0003-prime-and-elliptic-seed-schedules.md \
	docs/adr/ADR-0004-generation-zero-validation-and-evaluation.md \
	docs/adr/ADR-0005-generation-zero-public-run-integration.md \
	docs/adr/ADR-0006-deterministic-tournament-selection.md \
	docs/adr/ADR-0007-deterministic-crossover-dispatch.md \
	docs/adr/ADR-0008-deterministic-mutation-dispatch.md \
	docs/adr/ADR-0009-bounded-child-population-ownership.md \
	docs/adr/ADR-0010-versioned-operator-substreams-and-parent-pair-planning.md \
	docs/adr/ADR-0011-deterministic-complete-pair-child-production.md \
	docs/adr/ADR-0012-deterministic-odd-tail-elite-cloning.md \
	docs/adr/ADR-0013-deterministic-produced-child-evaluation.md \
	docs/adr/ADR-0014-atomic-generation-advancement.md \
	docs/adr/ADR-0015-bounded-public-multigeneration-run.md \
	docs/adr/ADR-0016-layered-source-to-source-c-optimizer.md \
	docs/adr/ADR-0017-explicit-public-termination-reason.md \
	docs/adr/ADR-0018-bounded-generation-statistics.md \
	docs/adr/ADR-0019-read-only-generation-observer.md \
	docs/adr/ADR-0020-deterministic-application-requested-stopping.md \
	docs/adr/ADR-0021-versioned-fitness-comparison-policy.md \
	docs/adr/ADR-0022-bounded-deterministic-diversity.md \
	docs/adr/ADR-0023-deterministic-convergence-and-stagnation.md \
	docs/adr/ADR-0024-generalized-deterministic-elite-preservation.md \
	docs/adr/ADR-0025-stable-rank-based-parent-selection.md \
	docs/adr/ADR-0026-human-readable-abstraction-and-audit-projection.md \
	docs/adr/ADR-0027-reference-byte-genome-operators.md \
	docs/adr/ADR-0028-evidence-driven-adaptive-mutation.md \
	docs/adr/ADR-0029-opt-in-secure-erasure-lifecycle.md \
	docs/adr/ADR-0030-versioned-checkpoint-and-deterministic-resume.md \
	docs/adr/ADR-0031-deterministic-population-storage-recycling.md \
	docs/adr/ADR-0032-deterministic-bounded-parallel-evaluation.md \
	docs/adr/ADR-0033-reproducible-core-benchmark-evidence.md \
	docs/adr/ADR-0042-structured-recipe-evolution.md \
	docs/adr/ADR-0043-bounded-parallel-source-orchestration.md \
	docs/adr/ADR-0046-rea-assisted-recovery-and-source-admission.md \
	docs/adr/ADR-0048-evo-rea-build-runner-and-encrypted-source-vault.md \
	docs/adr/ADR-0049-language-matched-security-checks.md \
	docs/specs/EVO-001-library-contract.md \
	docs/specs/EVO-002-source-optimizer-contract.md \
	docs/specs/EVO-004-rea-recovery-integration-contract.md \
	docs/schemas/evo-project-orchestration-v1.schema.json \
	docs/schemas/evo-project-search-orchestration-trace-v1.schema.json \
	docs/schemas/evo-project-search-v1.schema.json \
	docs/engineering/stability-baseline.json \
	docs/engineering/version-surfaces.md \
	docs/engineering/code-scanning-approvals.toml \
	docs/engineering/code-scanning-dispositions.toml \
	docs/engineering/CODE-SCANNING-WAIVERS.md \
	docs/architecture.md \
	docs/roadmap.md \
	LICENSE \
	LICENSES/Apache-2.0.txt \
	NOTICE \
	CONTRIBUTING.md \
	scripts/verify-installed-core-version.sh \
	tests/CMakeLists.txt \
	tests/validate_project_orchestration.py \
	tests/validate_project_search.py \
	SECURITY.md \
	scripts/stability_baseline.py \
	tests/test_stability_baseline.py \
	docs/adr/ADR-0051-stability-contract-and-release-baseline.md \
	docs/specs/EVO-005-compatibility-contract.md \
	build-aux/.gitkeep \
	m4/.gitkeep
