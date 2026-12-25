<!-- Generated from registry/*.v1.json by scripts/generate.mjs. Do not edit by hand. -->

# Spriglet allele registry and dominance table

- Registry version: `1.0.0`
- Dominance version: `1.0.0`

Rank 1 is the most dominant. The order of the two alleles never changes what shows.
An ID is a gene code plus the order the allele was registered in. It does not encode the display name or the dominance rank.

## Base color (`BC`)

| Rank | ID | Name |
| --- | --- | --- |
| 1 | `BC01` | moss |
| 2 | `BC02` | butter |
| 3 | `BC03` | coral |
| 4 | `BC04` | pond-blue |

What an animal shows for each pair of alleles:

| Shows | moss | butter | coral | pond-blue |
| --- | --- | --- | --- | --- |
| **moss** | moss | moss | moss | moss |
| **butter** | moss | butter | butter | butter |
| **coral** | moss | butter | coral | coral |
| **pond-blue** | moss | butter | coral | pond-blue |

## Pattern (`PT`)

| Rank | ID | Name |
| --- | --- | --- |
| 1 | `PT02` | spots |
| 2 | `PT01` | clear |
| 3 | `PT04` | freckles |
| 4 | `PT03` | bands |

What an animal shows for each pair of alleles:

| Shows | spots | clear | freckles | bands |
| --- | --- | --- | --- | --- |
| **spots** | spots | spots | spots | spots |
| **clear** | spots | clear | clear | clear |
| **freckles** | spots | clear | freckles | freckles |
| **bands** | spots | clear | freckles | bands |

## Eye shape (`ES`)

| Rank | ID | Name |
| --- | --- | --- |
| 1 | `ES01` | round |
| 2 | `ES02` | oval |
| 3 | `ES03` | teardrop |

What an animal shows for each pair of alleles:

| Shows | round | oval | teardrop |
| --- | --- | --- | --- |
| **round** | round | round | round |
| **oval** | round | oval | oval |
| **teardrop** | round | oval | teardrop |

## Eye color (`EC`)

| Rank | ID | Name |
| --- | --- | --- |
| 1 | `EC01` | cocoa |
| 2 | `EC02` | amber |
| 3 | `EC03` | jade |
| 4 | `EC04` | midnight |

What an animal shows for each pair of alleles:

| Shows | cocoa | amber | jade | midnight |
| --- | --- | --- | --- | --- |
| **cocoa** | cocoa | cocoa | cocoa | cocoa |
| **amber** | cocoa | amber | amber | amber |
| **jade** | cocoa | amber | jade | jade |
| **midnight** | cocoa | amber | jade | midnight |

## Crest (`CR`)

| Rank | ID | Name | Fixed color |
| --- | --- | --- | --- |
| 1 | `CR01` | petal | coral red |
| 2 | `CR02` | scallop | pale yellow |
| 3 | `CR03` | twin-leaf | leaf green |

What an animal shows for each pair of alleles:

| Shows | petal | scallop | twin-leaf |
| --- | --- | --- | --- |
| **petal** | petal | petal | petal |
| **scallop** | petal | scallop | scallop |
| **twin-leaf** | petal | scallop | twin-leaf |

## Tail (`TL`)

| Rank | ID | Name | Fixed color |
| --- | --- | --- | --- |
| 1 | `TL01` | leaf | leaf green |
| 2 | `TL02` | heart-leaf | coral red |
| 3 | `TL03` | sprout | leaf green |

What an animal shows for each pair of alleles:

| Shows | leaf | heart-leaf | sprout |
| --- | --- | --- | --- |
| **leaf** | leaf | leaf | leaf |
| **heart-leaf** | leaf | heart-leaf | heart-leaf |
| **sprout** | leaf | heart-leaf | sprout |
