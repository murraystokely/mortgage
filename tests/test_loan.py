from decimal import Decimal
import pytest

from mortgage import Loan


def convert(value):
    return Decimal(value).quantize(Decimal('0.01'))


@pytest.fixture(scope='class')
def loan_200k():
    return Loan(principal=200000, interest=.06, term=30)


class TestLoan(object):

    def test_monthly_payment(self, loan_200k):
        assert convert(loan_200k.monthly_payment) == convert(1199.10)

    # Expected values independently derived by iterating the amortization
    # schedule in a spreadsheet using the rounded payment of $1,199.10
    # with ROUND_HALF_EVEN interest rounding on a $200k, 6%, 30yr loan.
    #
    # Key changes from the original test values (which used an unrounded
    # payment of $1,199.1010503...):
    #
    # Payment #5 total_interest: 4990.00 -> 4989.99
    #   Month 2 interest on $199,800.90 = $999.0045 rounds to $999.00
    #   (not $999.004500... from formula), cumulating 1 cent less by month 5.
    #
    # Payment #10 balance: 197963.59 -> 197963.60
    #   Cumulative effect of using $1,199.10 vs $1,199.1010503... per month.
    #
    # Payment #360 principal: 1193.14 -> 1194.17
    #   Final payment is adjusted to exactly zero out the remaining balance.
    #   The remaining balance at payment 359 is $1,194.17, not $1,193.14.
    #
    # Payment #360 total_interest: 231676.38 -> 231677.04
    #   Cumulative effect of rounding each month's interest independently.

    nth_principal = [
        (1, 199.10),
        (5, 203.11),
        (10, 208.24),
        (360, 1194.17)
    ]

    @pytest.mark.parametrize('nth_payment, principal', nth_principal)
    def test_nth_principal_payment(self, loan_200k, nth_payment, principal):
        assert convert(loan_200k.schedule(nth_payment).principal) == convert(principal)

    nth_interest = [
        (1, 1000.00),
        (5, 995.99),
        (10, 990.86),
        (360, 5.97)
    ]

    @pytest.mark.parametrize('nth_payment, interest', nth_interest)
    def test_nth_interest_payment(self, loan_200k, nth_payment, interest):
        assert convert(loan_200k.schedule(nth_payment).interest) == convert(interest)

    nth_total_interest = [
        (1, 1000.00),
        (5, 4989.99),
        (10, 9954.60),
        (360, 231677.04)
    ]

    @pytest.mark.parametrize('nth_payment, total_interest', nth_total_interest)
    def test_nth_total_interest_payment(self, loan_200k, nth_payment, total_interest):
        assert convert(loan_200k.schedule(nth_payment).total_interest) == convert(total_interest)

    nth_balance = [
        (1, 199800.90),
        (5, 198994.49),
        (10, 197963.60),
        (360, 0)
    ]

    @pytest.mark.parametrize('nth_payment, balance', nth_balance)
    def test_nth_balance(self, loan_200k, nth_payment, balance):
        assert convert(loan_200k.schedule(nth_payment).balance) == convert(balance)

    def test_original_balance(self, loan_200k):
        assert loan_200k.principal == convert(200000.00)

    def test_interest_rate(self, loan_200k):
        assert loan_200k.interest == convert(.06)

    def test_apy(self, loan_200k):
        assert loan_200k.apy == convert(6.17)

    def test_apr(self, loan_200k):
        assert loan_200k.apr == convert(6.00)

    def test_term(self, loan_200k):
        assert loan_200k.term == 30

    def test_total_principal(self, loan_200k):
        assert loan_200k.total_principal == convert(200000.00)

    def test_total_interest(self, loan_200k):
        assert loan_200k.total_interest == convert(231677.04)

    def test_total_paid(self, loan_200k):
        assert loan_200k.total_paid == convert(431677.04)

    def test_interest_to_principle(self, loan_200k):
        assert loan_200k.interest_to_principle == 115.8

    def test_years_to_pay(self, loan_200k):
        assert loan_200k.years_to_pay == 30


class TestAmortizationRounding:
    """Verify that the schedule uses the rounded payment and is self-consistent.

    Before this fix, _amortize() used the exact unrounded payment
    (e.g. $1,199.1010503... instead of $1,199.10).  This caused:

    1. principal + interest != payment when values are rounded to cents
    2. final balance ≈ 1e-20 instead of exactly zero
    3. sum of principal payments != original loan amount
    """

    def test_schedule_uses_rounded_payment(self):
        loan = Loan(principal=200000, interest=.06, term=30)
        schedule = loan.schedule()
        rounded = loan.monthly_payment
        for inst in schedule[1:-1]:
            assert convert(inst.payment) == rounded

    def test_principal_plus_interest_equals_payment(self):
        loan = Loan(principal=200000, interest=.06, term=30)
        for inst in loan.schedule()[1:]:
            total = convert(inst.principal) + convert(inst.interest)
            assert total == convert(inst.payment)

    def test_final_balance_is_exactly_zero(self):
        loan = Loan(principal=200000, interest=.06, term=30)
        final = loan.schedule()[-1]
        assert final.balance == Decimal(0)

    def test_balance_decreases_monotonically(self):
        loan = Loan(principal=200000, interest=.06, term=30)
        schedule = loan.schedule()
        for i in range(1, len(schedule)):
            assert schedule[i].balance < schedule[i - 1].balance

    def test_total_principal_repaid_equals_original_amount(self):
        loan = Loan(principal=200000, interest=.06, term=30)
        schedule = loan.schedule()
        total_principal = sum(convert(inst.principal) for inst in schedule[1:])
        assert total_principal == convert(200000)


class TestScheduleConsistency:
    """Verify schedule invariants hold across multiple loan configurations."""

    loan_params = [
        (200000, .06, 30),
        (131250, .0425, 30),
        (106500, .035, 15),
        (137500, .06938, 30),
        (300000, .07, 30),
        (50000, .05, 10),
    ]

    @pytest.mark.parametrize('principal, interest, term', loan_params)
    def test_final_balance_zero(self, principal, interest, term):
        loan = Loan(principal=principal, interest=interest, term=term)
        assert loan.schedule()[-1].balance == Decimal(0)

    @pytest.mark.parametrize('principal, interest, term', loan_params)
    def test_total_principal_repaid(self, principal, interest, term):
        loan = Loan(principal=principal, interest=interest, term=term)
        total = sum(convert(inst.principal) for inst in loan.schedule()[1:])
        assert total == convert(principal)

    @pytest.mark.parametrize('principal, interest, term', loan_params)
    def test_all_payments_reconcile(self, principal, interest, term):
        loan = Loan(principal=principal, interest=interest, term=term)
        for inst in loan.schedule()[1:]:
            assert convert(inst.principal) + convert(inst.interest) == convert(inst.payment)

    @pytest.mark.parametrize('principal, interest, term', loan_params)
    def test_schedule_length(self, principal, interest, term):
        loan = Loan(principal=principal, interest=interest, term=term)
        expected = term * loan.n_periods + 1
        assert len(loan.schedule()) == expected
