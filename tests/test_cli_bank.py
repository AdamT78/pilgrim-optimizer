from __future__ import annotations

from pilgrim.cli import main


def test_cli_legal_actions_show_an_owned_banks_substitution(capsys) -> None:
    """A Bank the seat already holds spends its substitution on the action itself."""
    own_exit = main(["legal-actions", "scenarios/bank_active_ordination_substitution_001.json"])
    own_output = capsys.readouterr().out

    assert own_exit == 0
    assert "use building: bank to replace 1 wheat with 1 silver for this transaction" in own_output
    assert "hire building: bank" not in own_output


def test_cli_legal_actions_no_longer_fold_a_paid_bank_hire_into_the_substitution(capsys) -> None:
    """A Bank the seat must pay for is hired by a committed step, so no action carries its hire.

    THIS GUARD USED TO SAY THE OPPOSITE and the fold it described is gone. An action hired the
    Bank in the same fields that recorded the substitution, which was the only way in while a
    hired Bank could pay for nothing but the costs of the action that hired it. Its silver
    settles hire fees now, in every window, including fees owed before an action exists -- so
    the hire had to become reachable earlier, and two ways into one building would have been two
    spellings of one turn.
    """
    exit_code = main(["legal-actions", "scenarios/bank_hire_market_ordination_001.json"])
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "hire building: bank" not in output
    assert "use building: bank to replace" not in output


def test_cli_legal_actions_do_not_fold_wagon_yard_free_bank_hire_into_an_action(capsys) -> None:
    exit_code = main(
        ["legal-actions", "scenarios/wagon_yard_active_free_hire_market_bank_ordination_001.json"]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "use building: wagon_yard to hire bank from market for free" not in output
    assert "use building: bank to replace" not in output
