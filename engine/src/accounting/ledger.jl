# Double-entry ledger — architectural SFC enforcement.
# Every stock change in the simulation MUST go through these functions.
# verify_sfc! is a CHECK, not a correction — failure means a bug.
module LedgerMod

export Ledger, LedgerEntry, transfer!, create_loan!, repay_loan!,
       issue_bond!, pay_interest!, verify_sfc!, entry_count

"""A single double-entry ledger record."""
struct LedgerEntry
    from_agent::Symbol
    from_account::Symbol
    to_agent::Symbol
    to_account::Symbol
    amount::Float64
    step::Int
    entry_type::Symbol
end

"""Append-only audit trail of all stock changes."""
mutable struct Ledger
    entries::Vector{LedgerEntry}
end
Ledger() = Ledger(LedgerEntry[])

const SFC_TOLERANCE = 1e-8

"""
    transfer!(l, from_agent, from_acct, from_ref, to_agent, to_acct, to_ref, amount, step)

Debit `from_ref` and credit `to_ref` by `amount`. Records a ledger entry.
"""
function transfer!(l::Ledger,
                   from_agent::Symbol, from_acct::Symbol, from_ref::Ref{Float64},
                   to_agent::Symbol,   to_acct::Symbol,   to_ref::Ref{Float64},
                   amount::Float64, step::Int)
    @assert amount >= 0.0 "Negative transfer $amount — use reverse direction"
    from_ref[] -= amount
    to_ref[]   += amount
    push!(l.entries, LedgerEntry(from_agent, from_acct, to_agent, to_acct,
                                 amount, step, :transfer))
    return nothing
end

"""
    create_loan!(l, loans_ref, deposits_ref, amount, step)

Endogenous money creation: bank creates a loan (asset) and simultaneously
credits the borrower's deposit (liability). Both increase by `amount`.
"""
function create_loan!(l::Ledger,
                      loans_ref::Ref{Float64}, deposits_ref::Ref{Float64},
                      amount::Float64, step::Int)
    @assert amount >= 0.0 "Negative loan creation $amount"
    loans_ref[]    += amount
    deposits_ref[] += amount
    push!(l.entries, LedgerEntry(:bank, :loans, :borrower, :deposits,
                                 amount, step, :loan_create))
    return nothing
end

"""
    repay_loan!(l, loans_ref, deposits_ref, amount, step)

Money destruction: borrower repays loan, reducing both the loan (bank asset)
and the deposit (bank liability) by `amount`.
"""
function repay_loan!(l::Ledger,
                     loans_ref::Ref{Float64}, deposits_ref::Ref{Float64},
                     amount::Float64, step::Int)
    @assert amount >= 0.0 "Negative loan repayment $amount"
    loans_ref[]    -= amount
    deposits_ref[] -= amount
    push!(l.entries, LedgerEntry(:borrower, :deposits, :bank, :loans,
                                 amount, step, :loan_repay))
    return nothing
end

"""
    issue_bond!(l, bonds_ref, issuer_deposits_ref, buyer_deposits_ref, buyer_bonds_ref, amount, step)

Government bond issuance: government increases bonds_outstanding,
buyer pays from deposits and receives sovereign bond holding.
"""
function issue_bond!(l::Ledger,
                     bonds_ref::Ref{Float64},
                     issuer_deposits_ref::Ref{Float64},
                     buyer_deposits_ref::Ref{Float64},
                     buyer_bonds_ref::Ref{Float64},
                     amount::Float64, step::Int)
    @assert amount >= 0.0 "Negative bond issuance $amount"
    bonds_ref[]           += amount   # government liability increases
    issuer_deposits_ref[] += amount   # government receives cash
    buyer_deposits_ref[]  -= amount   # buyer pays cash
    buyer_bonds_ref[]     += amount   # buyer receives bond
    push!(l.entries, LedgerEntry(:government, :bonds, :buyer, :sovereign_bonds,
                                 amount, step, :bond_issue))
    return nothing
end

"""
    pay_interest!(l, from_agent, from_acct, from_ref, to_agent, to_acct, to_ref, amount, step)

Interest payment — delegates to transfer!.
"""
function pay_interest!(l::Ledger,
                       from_agent::Symbol, from_acct::Symbol, from_ref::Ref{Float64},
                       to_agent::Symbol,   to_acct::Symbol,   to_ref::Ref{Float64},
                       amount::Float64, step::Int)
    from_ref[] -= amount
    to_ref[]   += amount
    push!(l.entries, LedgerEntry(from_agent, from_acct, to_agent, to_acct,
                                 amount, step, :interest))
    return nothing
end

"""
    verify_sfc!(total_assets, total_liabilities, step) -> Bool

Check that total financial assets equal total financial liabilities.
Throws `ErrorException` on violation — this is a BUG, not a rounding issue.
"""
function verify_sfc!(total_assets::Float64, total_liabilities::Float64, step::Int)::Bool
    diff = abs(total_assets - total_liabilities)
    scale = max(abs(total_assets), 1.0)
    if diff / scale > SFC_TOLERANCE
        error("SFC VIOLATION at step $step: assets=$total_assets, liabilities=$total_liabilities, diff=$diff")
    end
    return true
end

"""Number of entries recorded in the ledger."""
entry_count(l::Ledger)::Int = length(l.entries)

end # module LedgerMod
