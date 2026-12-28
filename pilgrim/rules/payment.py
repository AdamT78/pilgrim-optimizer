"""What a duty costs a seat, worked out in one place.

A DUTY NAMES A COST AND TWO BUILDINGS CHANGE IT. An Ordination names a wheat a step and a
Construct the stone on the card; a tile held in the minority adds a silver. The Bank lets silver
stand in for the stone or the wheat, one for one, for as much of it as the seat chooses. The Mill
waives the spending of up to two wheat the seat holds. Those two, and the order they are taken
in, are the whole of the arithmetic.

IT WAS WRITTEN OUT WHEREVER A TURN WAS PAID. Each duty that reads a turn back subtracted the
Bank's silver, asked the Mill, and checked what was held, in its own lines; the list of turns a
seat is offered did the same sums again in its own. Nothing made them agree, and where a building
was hired on the way they did not -- `tools/audits/offered_against_accepted.py` counts how. This
is the sum once, so that what is offered and what is accepted can both be asked of it.

THE BANK IS TAKEN FIRST AND THE MILL AFTER. The Bank pays: wheat it buys is never the seat's to
show. The Mill then waives what is still shown, up to two. Taken the other way round a Mill would
be a liability -- it would waive the two wheat the seat does not hold and leave the Bank nothing
to buy. The order is one line below, `shown_wheat` before `waived_wheat`, and a ruling that
changed it would change that line and nothing else.

IT KNOWS NOTHING OF HIRES. A fee is paid when a building is hired, before the action, against
the position as it stands; what a duty costs is asked of what is left. Ruled 28 December 2026.

AND IT IS ASKED BOTH WAYS ROUND. `price` answers for a payment somebody has named, which is a
turn being read back; `ways_to_pay` answers for a stock, which is the list of turns a seat is
offered. They are the same prices, so a turn that is offered is one that will be taken.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from pilgrim.rules.buildings import mill_wheat_waiver

#: WHAT THE BANK'S SILVER MAY STAND IN FOR. Piety is on the card and is owed by nothing yet.
BANK_REPLACED_RESOURCES: tuple[str, ...] = ("wheat", "stone", "piety")


@dataclass(frozen=True)
class Price:
    """One duty's cost: what it names, what the Bank bought, what the Mill waived, what is spent.

    THE NAMED FIGURES ARE THE DUTY'S AND THE REST FOLLOW FROM THEM. Nothing here is stored that
    could disagree with something else here: what leaves the seat is read off what was named.
    """

    named_stone: int = 0
    named_wheat: int = 0
    named_piety: int = 0
    tile_silver: int = 0
    bank_resource: str | None = None
    bank_silver: int = 0
    mill: bool = False

    def bought(self, resource: str) -> int:
        """How much of this resource the Bank's silver stood in for."""
        return self.bank_silver if self.bank_resource == resource else 0

    @property
    def stone(self) -> int:
        """The stone that leaves the seat."""
        return self.named_stone - self.bought("stone")

    @property
    def piety(self) -> int:
        return self.named_piety - self.bought("piety")

    @property
    def shown_wheat(self) -> int:
        """The wheat the seat must hold: what the duty names, less what the Bank bought.

        THIS IS THE HOLDING RULE. The Mill waives the spending and not the holding, so with a
        Mill or without one this is what has to be in the seat's hand.
        """
        return self.named_wheat - self.bought("wheat")

    @property
    def waived_wheat(self) -> int:
        """The wheat a Mill lets the seat show and keep."""
        return mill_wheat_waiver(self.shown_wheat) if self.mill else 0

    @property
    def wheat(self) -> int:
        """The wheat that leaves the seat."""
        return self.shown_wheat - self.waived_wheat

    @property
    def silver(self) -> int:
        """The silver that leaves the seat: the tile's and the Bank's together."""
        return self.tile_silver + self.bank_silver

    @property
    def spent(self) -> tuple[int, int, int]:
        """What leaves the seat: stone, silver, wheat."""
        return (self.stone, self.silver, self.wheat)

    def payable_from(self, held) -> bool:
        """Whether a seat holding this stock can pay: what leaves it, and the wheat it must show."""
        return (
            held.stone >= self.stone
            and held.silver >= self.silver
            and held.wheat >= self.shown_wheat
        )

    def with_mill(self, mill: bool) -> Price:
        """The same duty with a Mill in hand, or without one.

        A TURN IS READ BACK IN TWO GOES. Whether the Mill is in the turn at all depends on whether
        any wheat is left to show once the Bank has paid, so the Bank's share is settled first and
        the Mill asked after.
        """
        return replace(self, mill=mill)


def price(
    *,
    stone: int = 0,
    wheat: int = 0,
    piety: int = 0,
    tile_silver: int = 0,
    bank_resource: str | None = None,
    bank_silver: int = 0,
    mill: bool = False,
) -> Price:
    """Price one duty. Raises `ValueError` where the Bank is asked for what it cannot do.

    ONE RESOURCE, AND NO MORE OF IT THAN THE DUTY NAMES. The card gives one transaction in which
    silver replaces a single resource; replacing more than is owed would be silver given away.
    """
    named = {"stone": max(0, stone), "wheat": max(0, wheat), "piety": max(0, piety)}
    if bank_resource is None:
        if bank_silver != 0:
            raise ValueError("Bank silver_amount requires a replaced_resource.")
    else:
        if bank_resource not in BANK_REPLACED_RESOURCES:
            raise ValueError(f"Unsupported Bank replaced resource: {bank_resource}.")
        if bank_silver <= 0:
            raise ValueError("Bank substitution amount must be at least 1.")
        if bank_silver > named[bank_resource]:
            raise ValueError(f"Bank substitution exceeds required {bank_resource}.")
    return Price(
        named_stone=named["stone"],
        named_wheat=named["wheat"],
        named_piety=named["piety"],
        tile_silver=max(0, tile_silver),
        bank_resource=bank_resource,
        bank_silver=bank_silver,
        mill=mill,
    )


def ways_to_pay(
    held,
    *,
    stone: int = 0,
    wheat: int = 0,
    tile_silver: int = 0,
    mill: bool = False,
    bank: bool = False,
) -> tuple[Price, ...]:
    """Every price this duty can be paid at out of this stock, the plain one first.

    WITHOUT THE BANK THAT IS ONE PRICE OR NONE. With a Bank in hand and its transaction unspent
    it is also each amount of silver that may stand in for the stone or the wheat, in order.

    ONE IS LEFT OUT, AND ONLY ONE KIND: a price another price here beats outright -- no more of
    anything spent, and less of something. That is silver paid for a wheat the Mill was going to
    waive out of grain the seat is holding, and nothing else in the game today. It used to be
    refused by name, beside two refusals that were not this at all: a turn whose building the
    Wagon Yard had hired free, and a Bank hired in the coin it was then asked to replace. The
    first was never a rule. The second is a judgement about a turn -- the seat would have done
    better not to hire it -- and not a fact about a payment, so it is the search's to make and
    not the rules'. See section 7 of docs/architecture/search_and_pruning_model.md.
    """
    plain = price(stone=stone, wheat=wheat, tile_silver=tile_silver, mill=mill)
    asked = [plain]
    if bank:
        for resource, owed in (("stone", plain.named_stone), ("wheat", plain.named_wheat)):
            for silver in range(1, owed + 1):
                asked.append(
                    price(
                        stone=stone,
                        wheat=wheat,
                        tile_silver=tile_silver,
                        mill=mill,
                        bank_resource=resource,
                        bank_silver=silver,
                    )
                )
    payable = [cost for cost in asked if cost.payable_from(held)]
    return tuple(
        cost for cost in payable if not any(_beats(other, cost) for other in payable)
    )


def _beats(one: Price, other: Price) -> bool:
    """Whether `one` spends no more than `other` of anything, and less of something."""
    return one.spent != other.spent and all(
        a <= b for a, b in zip(one.spent, other.spent, strict=True)
    )
