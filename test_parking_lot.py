from datetime import datetime
import pytest
from parking_app import ParkingLot

T_IN = datetime(2026, 12, 8, 8, 0)

class ParkingLotCase:
    def setup_method(self):
        self.lot = ParkingLot(capacity=3)

    def teardown_method(self):
        self.lot.inside.clear()
        self.lot.debts.clear()
        self.lot.blacklist.clear()

class TestReq06CanEnter(ParkingLotCase):
    def test_positive_clean_plate_can_enter(self):
        assert self.lot.can_enter("59A-12345") is True

    def test_negative_blacklisted_plate_cannot_enter(self):
        self.lot.blacklist.add("59A-12345")
        assert self.lot.can_enter("59A-12345") is False
        with pytest.raises(ValueError, match="NOT_ALLOWED"):
            self.lot.check_in("59A-12345", "CAR", T_IN)

    @pytest.mark.parametrize("debt, expected", [
        (99_999, True), (100_000, False), (100_001, False)
    ])
    def test_edge_debt_around_100000(self, debt, expected):
        self.lot.debts["59A-12345"] = debt
        assert self.lot.can_enter("59A-12345") is expected

class TestReq07CheckInSuccess(ParkingLotCase):
    def test_positive_checkin_records_vehicle_and_increments_occupied(self):
        # Arrange
        plate = "59A-12345"
        # Act
        self.lot.check_in(plate, "MOTORBIKE", T_IN)
        # Assert
        assert self.lot.occupied == 1
        assert self.lot.inside[plate] == ("MOTORBIKE", T_IN)

    def test_edge_checkin_fills_last_slot(self):
        lot = ParkingLot(capacity=1)
        lot.check_in("59A-12345", "CAR", T_IN)
        assert lot.occupied == 1
        assert len(lot.inside) == 1

class TestReq08LotFull(ParkingLotCase):
    def test_negative_checkin_when_full_raises_and_keeps_state(self):
        lot = ParkingLot(capacity=1)
        lot.check_in("59A-11111", "CAR", T_IN)
        with pytest.raises(ValueError, match="LOT_FULL"):
            lot.check_in("59B-22222", "CAR", T_IN)
        assert lot.occupied == 1
        assert "59B-22222" not in lot.inside

    def test_edge_zero_capacity_lot_always_full(self):
        with pytest.raises(ValueError, match="INVALID_CAPACITY"):
            ParkingLot(capacity=0)

class TestReq09AlreadyInside(ParkingLotCase):
    def test_negative_duplicate_checkin_raises_already_inside(self):
        self.lot.check_in("59A-12345", "CAR", T_IN)
        with pytest.raises(ValueError, match="ALREADY_INSIDE"):
            self.lot.check_in("59A-12345", "CAR", T_IN)

    def test_edge_duplicate_checkin_keeps_occupied_unchanged(self):
        self.lot.check_in("59A-12345", "CAR", T_IN)
        with pytest.raises(ValueError):
            self.lot.check_in("59A-12345", "CAR", T_IN)
        assert self.lot.occupied == 1

class TestReq10CheckOut(ParkingLotCase):
    def test_positive_checkout_returns_fee_updates_state_and_revenue(self):
        # Arrange
        self.lot.check_in("59A-12345", "MOTORBIKE", datetime(2026, 12, 8, 8, 0))
        # Act
        fee = self.lot.check_out("59A-12345", datetime(2026, 12, 8, 10, 0))
        # Assert
        assert fee == 5_000
        assert self.lot.occupied == 0
        assert "59A-12345" not in self.lot.inside
        assert self.lot.revenue == 5_000

    def test_positive_revenue_accumulates_across_checkouts(self):
        self.lot.check_in("59A-11111", "MOTORBIKE", datetime(2026, 12, 8, 8, 0))
        self.lot.check_in("59B-22222", "CAR", datetime(2026, 12, 8, 8, 0))
        self.lot.check_out("59A-11111", datetime(2026, 12, 8, 10, 0))
        self.lot.check_out("59B-22222", datetime(2026, 12, 8, 10, 0))
        assert self.lot.revenue == 25_000

class TestReq11NotInside(ParkingLotCase):
    def test_negative_checkout_unknown_plate_raises(self):
        with pytest.raises(ValueError, match="NOT_INSIDE"):
            self.lot.check_out("59Z-99999", T_IN)
        assert self.lot.occupied == 0
        assert self.lot.revenue == 0

    def test_negative_double_checkout_raises_not_inside(self):
        self.lot.check_in("59A-12345", "MOTORBIKE", datetime(2026, 12, 8, 8, 0))
        self.lot.check_out("59A-12345", datetime(2026, 12, 8, 9, 0))
        with pytest.raises(ValueError, match="NOT_INSIDE"):
            self.lot.check_out("59A-12345", datetime(2026, 12, 8, 10, 0))

class TestReq12LostTicket(ParkingLotCase):
    def test_positive_lost_ticket_adds_50000_to_fee_and_revenue(self):
        self.lot.check_in("59A-12345", "MOTORBIKE", datetime(2026, 12, 8, 8, 0))
        fee = self.lot.check_out("59A-12345", datetime(2026, 12, 8, 10, 0), lost_ticket=True)
        assert fee == 55_000
        assert self.lot.revenue == 55_000
        assert self.lot.occupied == 0

    def test_edge_lost_ticket_on_capped_car_fee(self):
        self.lot.check_in("59A-12345", "CAR", datetime(2026, 12, 8, 8, 0))
        fee = self.lot.check_out("59A-12345", datetime(2026, 12, 9, 10, 0), lost_ticket=True)
        assert fee == 250_000
        assert self.lot.revenue == 250_000
