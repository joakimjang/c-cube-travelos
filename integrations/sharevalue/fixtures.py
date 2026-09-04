"""Deterministic fare inventory for `ShareValueAirMockAdapter`."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from integrations.sharevalue.models import SVFareOffer, SVSegment


def _seg(carrier: str, no: str, o: str, d: str, dep: datetime, dur_min: int, cabin: str = "Y") -> SVSegment:
    return SVSegment(
        carrier=carrier,
        flightNo=no,
        depAirport=o,
        arrAirport=d,
        depTime=dep.isoformat(),
        arrTime=(dep + timedelta(minutes=dur_min)).isoformat(),
        cabin=cabin,
        durationMin=dur_min,
    )


def build_offers(origin: str, destination: str, departure: date, ret: date | None) -> list[SVFareOffer]:
    """Synthesise a few plausible offers for the requested O&D."""
    dep_dt = datetime.combine(departure, time(9, 0))
    offers = [
        SVFareOffer(
            offerKey=f"SV-{origin}{destination}-{departure:%Y%m%d}-DIRECT",
            validatingCarrier="KE",
            segments=[_seg("KE", "901", origin, destination, dep_dt, 720)],
            fareFamily="ECONOMY_FLEX",
            currency="USD",
            totalAmount=980.0,
            baggagePieces=2,
            lastTicketingDate=(dep_dt - timedelta(days=3)).isoformat(),
            refundable=True,
            changeable=True,
        ),
        SVFareOffer(
            offerKey=f"SV-{origin}{destination}-{departure:%Y%m%d}-1STOP",
            validatingCarrier="TK",
            segments=[
                _seg("TK", "91", origin, "IST", dep_dt, 660),
                _seg("TK", "80", "IST", destination, dep_dt + timedelta(minutes=780), 150),
            ],
            fareFamily="ECONOMY_LITE",
            currency="USD",
            totalAmount=740.0,
            baggagePieces=1,
            lastTicketingDate=(dep_dt - timedelta(days=1)).isoformat(),
            refundable=False,
            changeable=True,
        ),
    ]
    if ret is not None:
        ret_dt = datetime.combine(ret, time(18, 0))
        offers.append(
            SVFareOffer(
                offerKey=f"SV-{origin}{destination}-RT-{departure:%Y%m%d}-{ret:%Y%m%d}",
                validatingCarrier="KE",
                segments=[
                    _seg("KE", "901", origin, destination, dep_dt, 720),
                    _seg("KE", "902", destination, origin, ret_dt, 700),
                ],
                fareFamily="ECONOMY_STANDARD",
                currency="USD",
                totalAmount=1520.0,
                baggagePieces=2,
                lastTicketingDate=(dep_dt - timedelta(days=2)).isoformat(),
                refundable=True,
                changeable=True,
            )
        )
    return offers
