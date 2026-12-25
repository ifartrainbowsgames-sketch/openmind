export const DAY_SECONDS = 86400

/**
 * Returns every reason a pair cannot breed, in a fixed order. An empty list
 * means the pair is eligible, and an eligible pair always succeeds (D-005).
 * Times are absolute backend seconds, and a limit is over at its exact second.
 */
export function breedingBlockers(animalA, animalB, request, settings, now) {
  const either = (test) => test(animalA) || test(animalB)
  const checks = [
    ['RULESET_MISMATCH', request.rulesetVersion !== settings.rulesetVersion],
    ['SELF_PAIR', animalA.id === animalB.id],
    ['FROZEN', either((animal) => animal.frozen)],
    ['NOT_OWNER', either((animal) => animal.ownerId !== request.ownerId)],
    ['IMMATURE', either((animal) => now < animal.maturesAt)],
    ['ON_COOLDOWN', either((animal) => now < animal.cooldownUntil)],
    ['NO_BREEDS_LEFT', either((animal) => animal.breedsUsed >= settings.breedCap)],
  ]
  return checks.filter(([, blocked]) => blocked).map(([code]) => code)
}
