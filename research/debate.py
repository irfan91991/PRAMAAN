"""Analysts and judge select evidenced arguments. Free-form model text cannot create facts."""
from .forecast import identifier, number

ROLES = {
    "Business analyst": (("filing", "cashflow"), (
        ("The reported results provide a starting point for judging demand.", "A single result cannot establish repeatable growth.", "Compare recurring revenue and cash conversion across periods."),
        ("I would wait for evidence that earnings translate into cash.", "Working capital and one-off items can distort a headline result.", "Revisit after comparable cash-flow and earnings figures are available."))),
    "Skeptical analyst": (("filing", "valuation", "cashflow"), (
        ("The case depends on the price paid for future earnings.", "Better results can already be reflected in the share price.", "Revisit when comparable valuation and earnings assumptions can be checked."),
        ("A forecast based on one reporting period has a weak foundation.", "A short history can conceal reversals or accounting changes.", "Check a comparable earlier period and the reporting basis."))),
    "Market analyst": (("price", "benchmark", "quote", "market", "news", "sentiment"), (
        ("A market-wide move could explain a change in the share price.", "A single close cannot separate company news from index movement.", "Compare aligned company and benchmark returns over several sessions."),
        ("Recent coverage can identify questions for further research.", "Headline tone alone cannot establish a change in earnings.", "Check whether reported news is supported by a filing or an independent observation."))),
}
OUTCOME_TEMPLATES = (
    ("Demand strengthens and the earnings outlook improves relative to the benchmark.", 0.07, 0.02),
    ("Company and index prices appreciate at the same rate.", 0.015, 0.015),
    ("Weaker demand compresses the stock valuation while the benchmark holds up.", -0.05, 0.0),
)

# Each entry is a pair of price returns over the same 20-session horizon.
# Index 1 retains the original defaults. These are judgmental alternatives.
RETURN_PAIRS = (
    ((.035, .01), OUTCOME_TEMPLATES[0][1:], (.12, .03)),
    ((.005, .005), OUTCOME_TEMPLATES[1][1:], (.035, .035)),
    ((-.025, 0.), OUTCOME_TEMPLATES[2][1:], (-.12, -.015)),
)


def select_index(raw, key, size):
    value = raw[key]
    if type(value) is not int or value < 0 or value >= size:
        raise ValueError("Unknown choice")
    return value


def debate(items, scenario, model, growth_claim=None, cash_claim=None, developments=()):
    analysts = []
    cross = []
    for role, (kinds, choices) in ROLES.items():
        relevant = [i for i in items if i["kind"] in kinds]
        comparative = None
        if growth_claim and role in {"Business analyst", "Skeptical analyst"} and set(
                growth_claim["evidence_ids"]) <= {i["id"] for i in relevant}:
            if role == "Business analyst":
                comparative = (growth_claim["text"],
                               "One change does not establish how much of the result can recur.",
                               "Compare the next filing and management's explanation of the result.")
            else:
                comparative = ("The comparison covers two periods. It leaves the next quarter's results uncertain.",
                               growth_claim["text"],
                               "Check the next comparable period for a reversal and examine the reporting basis.")
            choices = (comparative, *choices)
        cash_choice = None
        if (cash_claim and role == "Business analyst" and
                set(cash_claim["evidence_ids"]) <= {i["id"] for i in relevant}):
            cash_choice = len(choices)
            choices = (*choices, (cash_claim["text"],
                                  "Working capital timing can change the cash collected in a single year.",
                                  "Compare operating cash flow with net profit in the next annual accounts."))
        if relevant and all(i["kind"] in {"news", "sentiment"} for i in relevant):
            choices = choices[1:]
        if not relevant:
            gaps = ("Evidence is missing for this lens.", "This snapshot cannot support a view from this lens.")
            selection = (model.select(role, f"As {role}, communicate the missing coverage. Select one of the two "
                                      'approved descriptions. Return {"choice":zero-based index}.', {"choices": gaps},
                                      lambda result: select_index(result, "choice", len(gaps))) if model else 0)
            analysts.append({"role": role, "position": gaps[selection],
                             "objection": "The position cannot be tested with this snapshot.",
                             "change_condition": "Add a source relevant to this lens.", "evidence_ids": []})
            continue

        def validate(result):
            index = select_index(result, "choice", len(choices))
            ids = result["evidence_ids"]
            if not isinstance(ids, list) or not 1 <= len(ids) <= 4 or not set(ids) <= {i["id"] for i in relevant}:
                raise ValueError("Invalid evidence references")
            return index, list(dict.fromkeys(ids))

        prompt = {"choices": [c[0] for c in choices], "evidence": relevant, "hypothetical": scenario}
        if comparative:
            prompt["reproduced_calculation"] = growth_claim["calculation"]
        if cash_choice is not None:
            prompt["cash_conversion"] = cash_claim["calculation"]
        if model:
            index, ids = model.select(role, f"As {role}, select the most defensible inference using your lens. "
                                      'Return {"choice":zero-based index,"evidence_ids":[relevant source IDs]}.',
                                      prompt, validate)
        else:
            index, ids = 0, [i["id"] for i in relevant[:2]]
        position, objection, change = choices[index]
        if comparative and index == 0:
            ids = list(dict.fromkeys([*ids, *growth_claim["evidence_ids"]]))
        if index == cash_choice:
            ids = list(dict.fromkeys([*ids, *cash_claim["evidence_ids"]]))
        analysts.append({"role": role, "position": position, "objection": objection, "change_condition": change,
                         "evidence_ids": ids})
    for analyst in analysts:
        analyst["argument_id"] = identifier(analyst["role"], analyst["position"], analyst["evidence_ids"])
    for role in ROLES:
        peers = [a for a in analysts if a["role"] != role]
        index = (model.select("Cross-examination by " + role,
                             f"As {role}, select the peer objection that most weakens your first pass. "
                             'Return {"peer":zero-based index}.', {"peers": peers, "own": next(
                                 a for a in analysts if a["role"] == role)},
                             lambda result: select_index(result, "peer", len(peers))) if model else 0)
        peer = peers[index]
        cross.append({"role": role, "responding_to": peer["role"], "response": peer["objection"] + " " + peer["change_condition"],
                      "evidence_ids": peer["evidence_ids"]})
    supported = [a for a in analysts if a["evidence_ids"]]
    if not supported:
        raise ValueError("No supported analyst arguments")
    development_ids = {row["id"] for row in developments}

    def judge_selection(result):
        lead = select_index(result, "lead", len(supported))
        opposition = select_index(result, "objection", len(analysts))
        if analysts[opposition]["role"] == supported[lead]["role"]:
            raise ValueError("Select a different analyst for the opposing case")
        weights = result["weights"]
        if not isinstance(weights, list) or len(weights) != len(OUTCOME_TEMPLATES):
            raise ValueError("Invalid scenario weights")
        values = [number(value) for value in weights]
        if min(values) < 0 or max(values) > 1 or abs(sum(values) - 1) > number(1e-10):
            raise ValueError("Invalid scenario weights")
        magnitudes = result.get("return_choices", [1] * len(RETURN_PAIRS))
        if not isinstance(magnitudes, list) or len(magnitudes) != len(RETURN_PAIRS):
            raise ValueError("Select one return pair for each scenario")
        for index, pairs in zip(magnitudes, RETURN_PAIRS):
            if type(index) is not int or not 0 <= index < len(pairs):
                raise ValueError("Unknown scenario return pair")
        influences = result.get("development_ids", [])
        if not isinstance(influences, list) or any(not isinstance(i, str) or i not in development_ids for i in influences):
            raise ValueError("Invalid reviewed development references")
        return lead, opposition, weights, magnitudes, list(dict.fromkeys(influences))

    if model:
        lead, opposition, weights, magnitudes, influences = model.select("Synthesis judge",
            "Choose the best-supported argument, a different analyst's strongest objection, and judgmental weights "
            "for the three mutually exclusive future outcomes. Consider the branch premise only when explicitly supplied. "
            "Choose one joint stock/index return pair for each path. Pair indices are zero-based; both price "
            "returns are fractions over 20 sessions. Treat them as modeling assumptions. "
            'Return {"lead":index into supported,"objection":index into analysts,"weights":[three fractions '
            'summing to one],"return_choices":[one pair index per path]}.' +
            (" Consider the reviewed filing developments when selecting weights and return pairs. "
             'Include "development_ids" listing only the supplied IDs that affected these choices.' if developments else ""),
            {"supported": supported, "analysts": analysts, "cross_examination": cross,
             "outcomes": [dict(assumption=t[0], return_pairs=pairs) for t, pairs in zip(OUTCOME_TEMPLATES, RETURN_PAIRS)],
             "hypothetical": scenario, **({"reviewed_developments": developments} if developments else {})}, judge_selection)
    else:
        lead = 0
        opposition = next(i for i, a in enumerate(analysts) if a["role"] != supported[lead]["role"])
        weights = [.55, .15, .30]
        magnitudes = [1] * len(RETURN_PAIRS)
        influences = []
    chosen, contrary = supported[lead], analysts[opposition]
    ids = list(dict.fromkeys(chosen["evidence_ids"] + contrary["evidence_ids"] + influences))
    judge = {"thesis": chosen["position"], "objection": contrary["objection"],
             "change_condition": contrary["change_condition"], "evidence_ids": ids,
             "lead_role": chosen["role"], "opposing_role": contrary["role"],
             "argument_assessments": [
                 {"argument_id": a["argument_id"], "analyst": a["role"],
                  "use": "lead thesis" if a is chosen else "strongest objection" if a is contrary else "considered"}
                 for a in analysts]}
    if developments:
        judge["reviewed_development_ids"] = [row["id"] for row in developments]
        judge["applied_development_ids"] = influences
    outcomes = []
    for path, pairs, choice, weight in zip(OUTCOME_TEMPLATES, RETURN_PAIRS, magnitudes, weights):
        stock, benchmark = pairs[choice]
        outcomes.append({"assumption": path[0], "stock_return": stock, "benchmark_return": benchmark,
                         "horizon_sessions": 20, "weight": weight, "evidence_ids": ids,
                         "return_basis": "Judgmental stock and benchmark price returns over 20 trading sessions.",
                         "return_pair_index": choice,
                         "argument_ids": [chosen["argument_id"], contrary["argument_id"]]})
    return analysts, cross, judge, outcomes
