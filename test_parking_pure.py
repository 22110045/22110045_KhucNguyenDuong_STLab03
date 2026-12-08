from datetime import datetime
import pytest
from parking_app import is_valid_plate, occupancy_rate, parked_hours, parking_fee

class TestReq01ValidPlate:
    def test_positive_standard_plate_is_valid(self):
        assert is_valid_plate("59A-12345")

    @pytest.mark.parametrize("plate", ["", "59a-12345", "59A12345", "59A-1234", "59AB-12345", "59A-123456"])
    def test_negative_invalid_plate_formats(self, plate):
        assert not is_valid_plate(plate)

    @pytest.mark.parametrize("plate", ["00A-00000", "99Z-99999"])
    def test_edge_boundary_digits_and_letters(self, plate):
        assert is_valid_plate(plate)

class TestReq02ParkedHours:
    def test_positive_90_minutes_rounds_up_to_2_hours(self):
        t_in = datetime(2026, 12, 8, 8, 0)     # Arrange
        t_out = datetime(2026, 12, 8, 9, 30)
        hours = parked_hours(t_in, t_out)      # Act
        assert hours == 2                      # Assert

    def test_negative_checkout_before_checkin_raises(self):
        with pytest.raises(ValueError, match="INVALID_TIME"):
            parked_hours(datetime(2026, 12, 8, 10, 0), datetime(2026, 12, 8, 9, 59))

    @pytest.mark.parametrize("minutes, expected", [
        (0, 1), (59, 1), (60, 1), (61, 2), (120, 2)
    ])
    def test_edge_minute_boundaries(self, minutes, expected):
        t_in = datetime(2026, 12, 8, 8, 0)
        t_out = datetime(2026, 12, 8, 8 + minutes // 60, minutes % 60)
        assert parked_hours(t_in, t_out) == expected

class TestReq03MotorbikeFee:
    @pytest.mark.parametrize("hours, expected", [(2, 5_000), (6, 9_000)])
    def test_positive_motorbike_fee_tiers(self, hours, expected):
        assert parking_fee("MOTORBIKE", hours) == expected

    @pytest.mark.parametrize("hours", [0, -2])
    def test_negative_non_positive_hours_raises(self, hours):
        with pytest.raises(ValueError, match="INVALID_HOURS"):
            parking_fee("MOTORBIKE", hours)

    @pytest.mark.parametrize("hours, expected", [
        (1, 5_000), (4, 5_000), (5, 7_000),
        (16, 29_000), (17, 30_000), (20, 30_000)
    ])
    def test_edge_motorbike_boundaries_and_cap(self, hours, expected):
        assert parking_fee("MOTORBIKE", hours) == expected

    def test_kill_m2_specifically(self):
        # Nếu hours = 4 và bị mutant M2 (hours < 4), nhánh 'else' sẽ chạy và tính toán có thể sai lệch cấu trúc luồng
        assert parking_fee("MOTORBIKE", 4) == 5_000

class TestReq04CarFeeAndVehicle:
    @pytest.mark.parametrize("hours, expected", [(1, 20_000), (5, 50_000)])
    def test_positive_car_fee_tiers(self, hours, expected):
        assert parking_fee("CAR", hours) == expected

    @pytest.mark.parametrize("vehicle", ["TRUCK", "BICYCLE", ""])
    def test_negative_unknown_vehicle_raises(self, vehicle):
        with pytest.raises(ValueError, match="INVALID_VEHICLE"):
            parking_fee(vehicle, 2)

    @pytest.mark.parametrize("hours, expected", [
        (2, 20_000), (3, 30_000), (19, 190_000), (20, 200_000), (25, 200_000)
    ])
    def test_edge_car_boundaries_and_cap(self, hours, expected):
        assert parking_fee("CAR", hours) == expected

class TestReq05OccupancyRate:
    def test_positive_fraction_rate_approx(self):
        assert occupancy_rate(1, 3) == pytest.approx(33.3333, abs=1e-4)

    @pytest.mark.parametrize("capacity", [0, -5])
    def test_negative_invalid_capacity_raises(self, capacity):
        with pytest.raises(ValueError, match="INVALID_CAPACITY"):
            occupancy_rate(1, capacity)

    @pytest.mark.parametrize("occupied, capacity, expected", [
        (0, 10, 0.0), (10, 10, 100.0)
    ])
    def test_edge_empty_and_full_lot_rates(self, occupied, capacity, expected):
        assert occupancy_rate(occupied, capacity) == expected
