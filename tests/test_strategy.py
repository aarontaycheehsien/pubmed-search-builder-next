import pytest

from psb.strategy import (
    Strategy,
    StrategyError,
    block_query,
    core_query,
    full_query,
    lint,
    numbered_lines,
    untagged_segments,
    wrap_term,
)


def make(blocks, combine=None, limits=None, optional=None):
    return Strategy.from_dict({"blocks": blocks, "combine": combine, "limits": limits or [], "optional": optional or []})


TWO = [
    {"id": "condition", "name": "Reflux", "terms": ['"Vesico-Ureteral Reflux"[Mesh]', "vesicoureteral reflux*[tiab]"]},
    {"id": "test", "name": "DMSA", "terms": ['"Technetium Tc 99m Dimercaptosuccinic Acid"[Mesh]', "DMSA[tiab]"]},
]


def test_queries_and_ablation_render():
    strategy = make(TWO)
    assert core_query(strategy) == (
        '("Vesico-Ureteral Reflux"[Mesh] OR vesicoureteral reflux*[tiab]) AND '
        '("Technetium Tc 99m Dimercaptosuccinic Acid"[Mesh] OR DMSA[tiab])'
    )
    assert core_query(strategy, exclude="condition") == block_query(strategy.blocks[1])


def test_custom_combine_substitutes_block_ids_only():
    strategy = make(TWO + [{"id": "us", "name": "US", "terms": ["ultrasonograph*[tiab]"]}], combine="condition AND (test OR us)")
    query = core_query(strategy)
    assert query.startswith('("Vesico-Ureteral Reflux"[Mesh]')
    assert "AND ((" in query and "OR (ultrasonograph*[tiab]))" in query
    assert not strategy.structural_errors()


def test_combine_cannot_silently_drop_a_searched_block():
    strategy = make(TWO, combine="condition")
    issues = lint(strategy, concepts=[{"id": b["id"], "role": "search"} for b in TWO])
    assert any(i["severity"] == "error" and "combine omits search blocks test" in i["message"] for i in issues)
    assert not make(TWO[:1], combine="condition", optional=TWO[1:]).structural_errors()


@pytest.mark.parametrize("bad", ["english[la]", {"query": "english[la]"}, {"clause": " "},
                                 {"clause": None}, {"clause": ["english[la]"]}])
def test_malformed_limit_reports_its_index(bad):
    with pytest.raises(StrategyError, match=r"limits\[1\].*clause"):
        make(TWO, limits=[{"clause": "humans[mh]"}, bad])


def test_limits_must_be_a_list():
    with pytest.raises(StrategyError, match="limits must be a list"):
        make(TWO, limits={"clause": "english[la]"})


def test_limits_render_not_and_and():
    strategy = make(TWO, limits=[{"clause": "NOT (animals[mh] NOT humans[mh])", "rationale": "human studies"},
                                 {"clause": "english[la]", "rationale": "protocol"}])
    assert full_query(strategy) == f"(({core_query(strategy)}) NOT ((animals[mh] NOT humans[mh]))) AND (english[la])"


def test_lowercase_exclusion_is_blocked_with_a_correction():
    issues = lint(make(TWO, limits=[{"clause": "not animals[mh]"}]))
    assert any(i["code"] == "lowercase_operator" and i["severity"] == "error"
               and i["location"] == "limit:1" and "NOT animals[mh]" in i["message"] for i in issues)


def test_wrap_term_only_wraps_top_level_operators():
    assert wrap_term("a[tiab] OR b[tiab]") == "(a[tiab] OR b[tiab])"
    assert wrap_term('"a OR b"[tiab]') == '"a OR b"[tiab]'
    assert wrap_term("(a[tiab] OR b[tiab])") == "(a[tiab] OR b[tiab])"


@pytest.mark.parametrize("compound", [
    "wheeze[tiab] AND(child[tiab])", "wheeze[tiab]AND (child[tiab])",
    "(wheeze[tiab])NOT(child[tiab])", '("A AND B"[tiab])OR(child[tiab])',
])
def test_top_level_operator_next_to_parenthesis_stays_in_its_term(compound):
    strategy = make([{"id": "a", "terms": ["asthma[tiab]", compound]}])
    assert full_query(strategy) == f"(asthma[tiab] OR ({compound}))"


def test_numbered_lines_preserve_compound_limits_and_exclusions():
    strategy = make(TWO, limits=[
        {"clause": "english[la] OR french[la]"},
        {"clause": "NOT review[pt] OR editorial[pt]"},
        {"clause": "NOT(animals[mh] NOT humans[mh])"},
    ])
    lines = numbered_lines(strategy)
    assert [line["text"] for line in lines[-3:]] == [
        "#7 AND (english[la] OR french[la])",
        "#8 NOT (review[pt] OR editorial[pt])",
        "#9 NOT (animals[mh] NOT humans[mh])",
    ]
    assert lines[-1]["query"] == full_query(strategy) == (
        f"((({core_query(strategy)}) AND (english[la] OR french[la])) NOT (review[pt] OR editorial[pt])) "
        "NOT ((animals[mh] NOT humans[mh]))")


def test_numbered_lines_reference_blocks():
    lines = numbered_lines(make(TWO, limits=[{"clause": "english[la]", "rationale": "x"}]))
    assert [l["text"] for l in lines] == [
        '"Vesico-Ureteral Reflux"[Mesh]', "vesicoureteral reflux*[tiab]", "#1 OR #2",
        '"Technetium Tc 99m Dimercaptosuccinic Acid"[Mesh]', "DMSA[tiab]", "#4 OR #5",
        "#3 AND #6", "#7 AND english[la]",
    ]


def test_structural_errors():
    strategy = make([{"id": "AND", "terms": []}, {"id": "x", "terms": ["a[tiab]"]}, {"id": "x", "terms": ["b[tiab]"]}], combine="x AND y")
    errors = " | ".join(strategy.structural_errors())
    assert "invalid block id 'AND'" in errors and "duplicate block id 'x'" in errors
    assert "has no terms" in errors and "unknown block ids: y" in errors


def codes(issues):
    return {i["code"] for i in issues}


def test_lint_catches_silent_failures():
    strategy = make([{"id": "a", "name": "", "terms": [
        "cat*[tiab]", "asthma and wheeze[tiab]", '"heart attack*"[tiab:~3]', 'foo[tiab] NOT bar[tiab]',
        "heart attack[tiab]", "heart attack[tiab]", '"Asthma/therapy"[Mesh]', "asthma[majr]", "foo[xyz]",
    ]}])
    found = codes(lint(strategy))
    assert {"short_truncation", "lowercase_operator", "proximity_wildcard", "not_operator",
            "duplicate", "subheading", "major_topic", "unknown_tag"} <= found


def test_multiword_tagged_run_is_not_untagged():
    assert untagged_segments("urinary tract infection*[tiab]") == []
    assert untagged_segments('asthma OR "wheeze"[tiab]') == ["asthma"]
    assert untagged_segments('"wheeze" asthma[tiab]') == ['"wheeze"']


def test_lint_layers_and_protocol_roles():
    strategy = make([{"id": "c", "name": "", "terms": ['"Asthma"[Mesh]']}, {"id": "o", "name": "", "terms": ["mortality[tiab]"]}])
    concepts = [{"id": "c", "role": "search"}, {"id": "o", "role": "screen"}, {"id": "p", "role": "search"}]
    found = codes(lint(strategy, concepts=concepts))
    assert {"no_text_layer", "no_mesh_layer", "screen_concept_searched", "concept_without_block"} <= found


def test_limit_without_rationale():
    assert "limit_without_rationale" in codes(lint(make(TWO, limits=[{"clause": "english[la]"}])))



def test_lint_flags_a_block_whose_terms_and_two_ideas():
    from psb.strategy import Strategy, lint
    compound = Strategy.from_dict({"blocks": [{"id": "vm", "terms": [
        "(metagenom*[tiab] AND virus*[tiab])", '("Metagenomics"[Mesh] AND "Viruses"[Mesh])', "virom*[tiab]"]}]})
    assert "compound_block" in {i["code"] for i in lint(compound)}
    split = Strategy.from_dict({"blocks": [{"id": "v", "terms": ["virus*[tiab]", '"Viruses"[Mesh]']},
                                           {"id": "m", "terms": ["metagenom*[tiab]", '"high AND low"[tiab]']}]})
    assert "compound_block" not in {i["code"] for i in lint(split)}


def test_optional_blocks_stay_out_of_the_query_and_the_line_set():
    strategy = make(TWO, optional=[{"id": "o", "name": "Outcome", "terms": ["mortality[tiab]"]}])
    assert "mortality" not in full_query(strategy) and all("mortality" not in l["text"] for l in numbered_lines(strategy))
    assert strategy.to_dict()["optional"] == [{"id": "o", "name": "Outcome", "terms": ["mortality[tiab]"]}]
    assert "optional" not in make(TWO).to_dict()  # absent when unused: existing strategies keep their hash


def test_optional_block_structure_and_lint():
    clash = make(TWO, optional=[{"id": TWO[0]["id"], "name": "", "terms": ["x[tiab]"]}, {"id": "o", "name": "", "terms": []}])
    errors = " ".join(clash.structural_errors())
    assert "already used" in errors and "optional block 'o' has no terms" in errors
    strategy = make(TWO, optional=[{"id": "o", "name": "", "terms": ["mortality", "cat*[tiab]"]}])
    concepts = [{"id": b["id"], "role": "search"} for b in TWO] + [{"id": "o", "role": "optional"}, {"id": "p", "role": "optional"}]
    issues = [i for i in lint(strategy, concepts=concepts) if i.get("location") == "optional:o"]
    by_code = {i["code"]: i["severity"] for i in issues}
    assert by_code == {"untagged": "info", "short_truncation": "error"}  # warnings are notes; errors still stop the eval
    assert "optional_untested" in codes(lint(strategy, concepts=concepts))  # concept p has no block to measure


def test_one_block_search_with_unsearched_concepts_is_noted_until_one_is_measured():
    one = [{"id": "c", "name": "", "terms": ['"Asthma"[Mesh]', "asthma*[tiab]"]}]
    concepts = [{"id": "c", "role": "search"}, {"id": "o", "role": "screen"}]
    assert "single_block_untested" in codes(lint(make(one), concepts=concepts))
    measured = make(one, optional=[{"id": "o", "name": "", "terms": ["mortality[tiab]"]}])
    found = codes(lint(measured, concepts=concepts))
    assert "single_block_untested" not in found and "optional_block_role" not in found
    assert "single_block_untested" not in codes(lint(make(TWO), concepts=concepts))
