/**
 * Every refusal a client can receive, with its HTTP status. No business refusal
 * is a 5xx: Second Life blocks a script after five 5xx responses in a minute.
 */
export const REFUSALS = {
  BAD_REQUEST: 400,
  UNAUTHENTICATED: 401,
  CLOCK_SKEW: 401,
  WRONG_GRID: 403,
  OWNER_MISMATCH: 403,
  NOT_FOUND: 404,
  UNKNOWN_ANIMAL: 404,
  ALREADY_DELIVERED: 409,
  ALREADY_RELEASED: 409,
  EPOCH_AHEAD: 409,
  LEASE_REQUIRED: 409,
  NOT_QUARANTINED: 409,
  OBJECT_IN_USE: 409,
  REQUEST_ID_REUSED: 409,
  STALE_INSTANCE: 409,
  BIND_TOKEN_INVALID: 410,
  INSTANCE_REVOKED: 410,
  /** Carries `reasons`, the ordered list from genetics.breedingBlockers. */
  NOT_ELIGIBLE: 422,
  PARTNER_NOT_PRESENT: 422,
  /** Carries `reason`, from the database function founder_release_blocker. */
  RELEASE_NOT_ALLOWED: 422,
  /** Quarantined as a suspected duplicate. */
  FROZEN: 423,
} as const

export type RefusalCode = keyof typeof REFUSALS

/**
 * Throw it inside a transaction to roll back. Return it to commit what was
 * already written, which is how a refusal that opens a quarantine persists.
 */
export class Refusal extends Error {
  readonly code: RefusalCode
  readonly detail: Record<string, unknown>

  constructor(code: RefusalCode, detail: Record<string, unknown> = {}) {
    super(code)
    this.code = code
    this.detail = detail
  }

  get status(): number {
    return REFUSALS[this.code]
  }
}
