# recommendation_benchmark: recommendation_benchmark/default

2026-12-22T10:22:07+00:00, commit `7fc2a47-dirty` (uncommitted changes), corpus `ac6aa4ed1f2a-f30d444a41df`, seed 0.

Datasets: `recommendation_benchmark_profiles@ddc30fdca095`, `recommendation_labels_ai_v2@5e06fc4dfc72`, `recommendation_labels_7b_ai@4d424ef4968b`

Counts: examples 25, scored 25, excluded 0, failed 0

## Results

```json
{
 "summary": {
  "development": {
   "profiles": 10,
   "systems": {
    "vector": {
     "ndcg_role@5": 0.8287176724201532,
     "ndcg_role@10": 0.7745910048419409,
     "ndcg_role@10_judged_only": 0.7745910048419409,
     "precision_role@10": 0.55,
     "recall_role@10": 0.6038447663447664,
     "ndcg_practical@5": 0.37402046175811815,
     "ndcg_practical@10": 0.3478739568903499,
     "ndcg_practical@10_judged_only": 0.3478739568903499,
     "precision_practical@10": 0.16,
     "recall_practical@10": 0.4830246913580247,
     "ndcg_qualified@5": 0.706781733084586,
     "ndcg_qualified@10": 0.6687316398278549,
     "ndcg_qualified@10_judged_only": 0.6687316398278549,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.29038504777964785,
     "ndcg_fit@10": 0.29867349802266885,
     "ndcg_fit@10_judged_only": 0.29867349802266885,
     "precision_fit@10": 0.15,
     "recall_fit@10": 0.5403439153439153,
     "unjudged@10": 0.0
    },
    "original formula": {
     "ndcg_role@5": 0.7387966615942415,
     "ndcg_role@10": 0.6358092959782725,
     "ndcg_role@10_judged_only": 0.6358092959782725,
     "precision_role@10": 0.4,
     "recall_role@10": 0.4256292318792319,
     "ndcg_practical@5": 0.5377225908502385,
     "ndcg_practical@10": 0.49700262442643606,
     "ndcg_practical@10_judged_only": 0.49700262442643606,
     "precision_practical@10": 0.19,
     "recall_practical@10": 0.6033950617283951,
     "ndcg_qualified@5": 0.6278490386143579,
     "ndcg_qualified@10": 0.5246461989564806,
     "ndcg_qualified@10_judged_only": 0.5246461989564806,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.4274283129408135,
     "ndcg_fit@10": 0.416652270883864,
     "ndcg_fit@10_judged_only": 0.416652270883864,
     "precision_fit@10": 0.16999999999999998,
     "recall_fit@10": 0.6051587301587301,
     "unjudged@10": 0.0
    },
    "weighted": {
     "ndcg_role@5": 0.7200830125333042,
     "ndcg_role@10": 0.6328994700021565,
     "ndcg_role@10_judged_only": 0.6328994700021565,
     "precision_role@10": 0.42000000000000004,
     "recall_role@10": 0.4797313797313797,
     "ndcg_practical@5": 0.6017701450289681,
     "ndcg_practical@10": 0.6149156623429458,
     "ndcg_practical@10_judged_only": 0.6149156623429458,
     "precision_practical@10": 0.21000000000000002,
     "recall_practical@10": 0.7422839506172839,
     "ndcg_qualified@5": 0.5858060516331121,
     "ndcg_qualified@10": 0.5263884890561052,
     "ndcg_qualified@10_judged_only": 0.5263884890561052,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.49609088140710805,
     "ndcg_fit@10": 0.5563035031712804,
     "ndcg_fit@10_judged_only": 0.5563035031712804,
     "precision_fit@10": 0.19,
     "recall_fit@10": 0.7440476190476191,
     "unjudged@10": 0.0
    },
    "weighted, unknown = 0": {
     "ndcg_role@5": 0.5801531143917563,
     "ndcg_role@10": 0.5832253329030098,
     "ndcg_role@10_judged_only": 0.5832253329030098,
     "precision_role@10": 0.38,
     "recall_role@10": 0.45280205905205906,
     "ndcg_practical@5": 0.5842425201287428,
     "ndcg_practical@10": 0.5852393376928469,
     "ndcg_practical@10_judged_only": 0.5852393376928469,
     "precision_practical@10": 0.2,
     "recall_practical@10": 0.6311728395061729,
     "ndcg_qualified@5": 0.43923259858164626,
     "ndcg_qualified@10": 0.4676756405236329,
     "ndcg_qualified@10_judged_only": 0.4676756405236329,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.4699552125979918,
     "ndcg_fit@10": 0.49331245468800483,
     "ndcg_fit@10_judged_only": 0.49331245468800483,
     "precision_fit@10": 0.18,
     "recall_fit@10": 0.6329365079365079,
     "unjudged@10": 0.0
    },
    "weighted, unknown left out": {
     "ndcg_role@5": 0.7265506389650871,
     "ndcg_role@10": 0.6461021246444957,
     "ndcg_role@10_judged_only": 0.6461021246444957,
     "precision_role@10": 0.44000000000000006,
     "recall_role@10": 0.5010246697746698,
     "ndcg_practical@5": 0.5576816867040792,
     "ndcg_practical@10": 0.5554020932662864,
     "ndcg_practical@10_judged_only": 0.5554020932662864,
     "precision_practical@10": 0.2,
     "recall_practical@10": 0.7283950617283951,
     "ndcg_qualified@5": 0.6054638611955888,
     "ndcg_qualified@10": 0.5461807961777332,
     "ndcg_qualified@10_judged_only": 0.5461807961777332,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.46430293666292527,
     "ndcg_fit@10": 0.5022380484707496,
     "ndcg_fit@10_judged_only": 0.5022380484707496,
     "precision_fit@10": 0.18,
     "recall_fit@10": 0.7301587301587301,
     "unjudged@10": 0.0
    },
    "without semantic": {
     "ndcg_role@5": 0.14486587882739646,
     "ndcg_role@10": 0.17247655648146448,
     "ndcg_role@10_judged_only": 0.17247655648146448,
     "precision_role@10": 0.08,
     "recall_role@10": 0.06553030303030302,
     "ndcg_practical@5": 0.18617019080931335,
     "ndcg_practical@10": 0.27756348732363245,
     "ndcg_practical@10_judged_only": 0.27756348732363245,
     "precision_practical@10": 0.08,
     "recall_practical@10": 0.2685185185185185,
     "ndcg_qualified@5": 0.04703652827859579,
     "ndcg_qualified@10": 0.09417580777251973,
     "ndcg_qualified@10_judged_only": 0.09417580777251973,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.17472948704665525,
     "ndcg_fit@10": 0.2953752978400959,
     "ndcg_fit@10_judged_only": 0.2953752978400959,
     "precision_fit@10": 0.07,
     "recall_fit@10": 0.2685185185185185,
     "unjudged@10": 0.0
    },
    "without required_skills": {
     "ndcg_role@5": 0.7204710866369763,
     "ndcg_role@10": 0.6489674832146217,
     "ndcg_role@10_judged_only": 0.6489674832146217,
     "precision_role@10": 0.44000000000000006,
     "recall_role@10": 0.4970924908424908,
     "ndcg_practical@5": 0.6003438529580096,
     "ndcg_practical@10": 0.5998437435838891,
     "ndcg_practical@10_judged_only": 0.5998437435838891,
     "precision_practical@10": 0.22000000000000003,
     "recall_practical@10": 0.7546296296296297,
     "ndcg_qualified@5": 0.6023622890775492,
     "ndcg_qualified@10": 0.5525837447590833,
     "ndcg_qualified@10_judged_only": 0.5525837447590833,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.5096187570846883,
     "ndcg_fit@10": 0.5364147224522315,
     "ndcg_fit@10_judged_only": 0.5364147224522315,
     "precision_fit@10": 0.2,
     "recall_fit@10": 0.7599206349206349,
     "unjudged@10": 0.0
    },
    "without preferred_skills": {
     "ndcg_role@5": 0.7200830125333042,
     "ndcg_role@10": 0.6328994700021565,
     "ndcg_role@10_judged_only": 0.6328994700021565,
     "precision_role@10": 0.42000000000000004,
     "recall_role@10": 0.4797313797313797,
     "ndcg_practical@5": 0.6017701450289681,
     "ndcg_practical@10": 0.6149156623429458,
     "ndcg_practical@10_judged_only": 0.6149156623429458,
     "precision_practical@10": 0.21000000000000002,
     "recall_practical@10": 0.7422839506172839,
     "ndcg_qualified@5": 0.5858060516331121,
     "ndcg_qualified@10": 0.5263884890561052,
     "ndcg_qualified@10_judged_only": 0.5263884890561052,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.49609088140710805,
     "ndcg_fit@10": 0.5563035031712804,
     "ndcg_fit@10_judged_only": 0.5563035031712804,
     "precision_fit@10": 0.19,
     "recall_fit@10": 0.7440476190476191,
     "unjudged@10": 0.0
    },
    "without seniority": {
     "ndcg_role@5": 0.7289828837897494,
     "ndcg_role@10": 0.6512971953022361,
     "ndcg_role@10_judged_only": 0.6512971953022361,
     "precision_role@10": 0.45,
     "recall_role@10": 0.48689158064158067,
     "ndcg_practical@5": 0.5583478328106555,
     "ndcg_practical@10": 0.5619547146958478,
     "ndcg_practical@10_judged_only": 0.5619547146958478,
     "precision_practical@10": 0.21000000000000002,
     "recall_practical@10": 0.7854938271604939,
     "ndcg_qualified@5": 0.5800877007595837,
     "ndcg_qualified@10": 0.5135318767142267,
     "ndcg_qualified@10_judged_only": 0.5135318767142267,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.4439369652276838,
     "ndcg_fit@10": 0.4604317306241884,
     "ndcg_fit@10_judged_only": 0.4604317306241884,
     "precision_fit@10": 0.18,
     "recall_fit@10": 0.7281746031746033,
     "unjudged@10": 0.0
    },
    "without location": {
     "ndcg_role@5": 0.8150858487915225,
     "ndcg_role@10": 0.7818040536066262,
     "ndcg_role@10_judged_only": 0.7818040536066262,
     "precision_role@10": 0.5700000000000001,
     "recall_role@10": 0.6490391552891552,
     "ndcg_practical@5": 0.4068092170241434,
     "ndcg_practical@10": 0.37940980326972396,
     "ndcg_practical@10_judged_only": 0.37940980326972396,
     "precision_practical@10": 0.16999999999999998,
     "recall_practical@10": 0.5617283950617283,
     "ndcg_qualified@5": 0.7119785416644114,
     "ndcg_qualified@10": 0.693758261557638,
     "ndcg_qualified@10_judged_only": 0.693758261557638,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.3227833349603127,
     "ndcg_fit@10": 0.3207583557263393,
     "ndcg_fit@10_judged_only": 0.3207583557263393,
     "precision_fit@10": 0.15,
     "recall_fit@10": 0.5634920634920635,
     "unjudged@10": 0.0
    },
    "without salary": {
     "ndcg_role@5": 0.7288300177007936,
     "ndcg_role@10": 0.6373968313350221,
     "ndcg_role@10_judged_only": 0.6373968313350221,
     "precision_role@10": 0.43,
     "recall_role@10": 0.4888222888222888,
     "ndcg_practical@5": 0.6017701450289681,
     "ndcg_practical@10": 0.6070295503195814,
     "ndcg_practical@10_judged_only": 0.6070295503195814,
     "precision_practical@10": 0.21000000000000002,
     "recall_practical@10": 0.7422839506172839,
     "ndcg_qualified@5": 0.5989265593843462,
     "ndcg_qualified@10": 0.533425052742295,
     "ndcg_qualified@10_judged_only": 0.533425052742295,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.49609088140710805,
     "ndcg_fit@10": 0.5490338991357794,
     "ndcg_fit@10_judged_only": 0.5490338991357794,
     "precision_fit@10": 0.19,
     "recall_fit@10": 0.7440476190476191,
     "unjudged@10": 0.0
    },
    "without freshness": {
     "ndcg_role@5": 0.7216504627195776,
     "ndcg_role@10": 0.6410780202658588,
     "ndcg_role@10_judged_only": 0.6410780202658588,
     "precision_role@10": 0.43,
     "recall_role@10": 0.49401709401709404,
     "ndcg_practical@5": 0.6034878422827956,
     "ndcg_practical@10": 0.6209054333999393,
     "ndcg_practical@10_judged_only": 0.6209054333999393,
     "precision_practical@10": 0.21000000000000002,
     "recall_practical@10": 0.7422839506172839,
     "ndcg_qualified@5": 0.5881572269125221,
     "ndcg_qualified@10": 0.5355966053517871,
     "ndcg_qualified@10_judged_only": 0.5355966053517871,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.49780857866093564,
     "ndcg_fit@10": 0.5625638729829898,
     "ndcg_fit@10_judged_only": 0.5625638729829898,
     "precision_fit@10": 0.19,
     "recall_fit@10": 0.7440476190476191,
     "unjudged@10": 0.0
    },
    "similarity only": {
     "ndcg_role@5": 0.8189797824306394,
     "ndcg_role@10": 0.763904865563703,
     "ndcg_role@10_judged_only": 0.763904865563703,
     "precision_role@10": 0.54,
     "recall_role@10": 0.5843371905871906,
     "ndcg_practical@5": 0.3761374425514331,
     "ndcg_practical@10": 0.34788276127131035,
     "ndcg_practical@10_judged_only": 0.34788276127131035,
     "precision_practical@10": 0.16,
     "recall_practical@10": 0.4830246913580247,
     "ndcg_qualified@5": 0.6921748981003153,
     "ndcg_qualified@10": 0.6545831077632932,
     "ndcg_qualified@10_judged_only": 0.6545831077632932,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.2925020285729628,
     "ndcg_fit@10": 0.2988874269250221,
     "ndcg_fit@10_judged_only": 0.2988874269250221,
     "precision_fit@10": 0.15,
     "recall_fit@10": 0.5403439153439153,
     "unjudged@10": 0.0
    },
    "similarity + skills": {
     "ndcg_role@5": 0.7941967800777554,
     "ndcg_role@10": 0.7494576949991959,
     "ndcg_role@10_judged_only": 0.7494576949991959,
     "precision_role@10": 0.53,
     "recall_role@10": 0.5746246808746809,
     "ndcg_practical@5": 0.3730873276004113,
     "ndcg_practical@10": 0.3584104648254528,
     "ndcg_practical@10_judged_only": 0.3584104648254528,
     "precision_practical@10": 0.15,
     "recall_practical@10": 0.5123456790123456,
     "ndcg_qualified@5": 0.6386367365755194,
     "ndcg_qualified@10": 0.6166120887048145,
     "ndcg_qualified@10_judged_only": 0.6166120887048145,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.2795531595431465,
     "ndcg_fit@10": 0.2934354601215178,
     "ndcg_fit@10_judged_only": 0.2934354601215178,
     "precision_fit@10": 0.13,
     "recall_fit@10": 0.5105820105820106,
     "unjudged@10": 0.0
    },
    "similarity + preferences": {
     "ndcg_role@5": 0.7511661144151943,
     "ndcg_role@10": 0.6501903522440664,
     "ndcg_role@10_judged_only": 0.6501903522440664,
     "precision_role@10": 0.44000000000000006,
     "recall_role@10": 0.481219474969475,
     "ndcg_practical@5": 0.5469812886036197,
     "ndcg_practical@10": 0.5480195934372902,
     "ndcg_practical@10_judged_only": 0.5480195934372902,
     "precision_practical@10": 0.22000000000000003,
     "recall_practical@10": 0.7978395061728395,
     "ndcg_qualified@5": 0.6163548965663554,
     "ndcg_qualified@10": 0.5308453389024589,
     "ndcg_qualified@10_judged_only": 0.5308453389024589,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.42913365345097293,
     "ndcg_fit@10": 0.4620189485778308,
     "ndcg_fit@10_judged_only": 0.4620189485778308,
     "precision_fit@10": 0.19,
     "recall_fit@10": 0.7440476190476191,
     "unjudged@10": 0.0
    },
    "similarity + skills + level": {
     "ndcg_role@5": 0.8150858487915225,
     "ndcg_role@10": 0.7822575846679886,
     "ndcg_role@10_judged_only": 0.7822575846679886,
     "precision_role@10": 0.5700000000000001,
     "recall_role@10": 0.6490391552891552,
     "ndcg_practical@5": 0.4068092170241434,
     "ndcg_practical@10": 0.3695613849923434,
     "ndcg_practical@10_judged_only": 0.3695613849923434,
     "precision_practical@10": 0.16,
     "recall_practical@10": 0.5246913580246914,
     "ndcg_qualified@5": 0.7119785416644114,
     "ndcg_qualified@10": 0.6937955306773869,
     "ndcg_qualified@10_judged_only": 0.6937955306773869,
     "precision_qualified@10": 0.0,
     "recall_qualified@10": null,
     "ndcg_fit@5": 0.3227833349603127,
     "ndcg_fit@10": 0.31090993744895884,
     "ndcg_fit@10_judged_only": 0.31090993744895884,
     "precision_fit@10": 0.14,
     "recall_fit@10": 0.5264550264550265,
     "unjudged@10": 0.0
    }
   }
  },
  "final": {
   "profiles": 15,
   "systems": {
    "vector": {
     "ndcg_role@5": 0.8366553880944345,
     "ndcg_role@10": 0.8208836117685612,
     "ndcg_role@10_judged_only": 0.8208836117685612,
     "precision_role@10": 0.5933333333333334,
     "recall_role@10": 0.7539821289821289,
     "ndcg_practical@5": 0.44477317133738914,
     "ndcg_practical@10": 0.461047289857399,
     "ndcg_practical@10_judged_only": 0.461047289857399,
     "precision_practical@10": 0.2733333333333333,
     "recall_practical@10": 0.6105158730158731,
     "ndcg_qualified@5": 0.6163643392577586,
     "ndcg_qualified@10": 0.6536351874849078,
     "ndcg_qualified@10_judged_only": 0.6536351874849078,
     "precision_qualified@10": 0.22666666666666666,
     "recall_qualified@10": 0.6554945054945056,
     "ndcg_fit@5": 0.43982151100007855,
     "ndcg_fit@10": 0.4630415473170835,
     "ndcg_fit@10_judged_only": 0.4630415473170835,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7005189255189255,
     "unjudged@10": 0.0
    },
    "original formula": {
     "ndcg_role@5": 0.7212411133404932,
     "ndcg_role@10": 0.6838976313135422,
     "ndcg_role@10_judged_only": 0.6838976313135422,
     "precision_role@10": 0.4266666666666667,
     "recall_role@10": 0.5579033929033929,
     "ndcg_practical@5": 0.4869372177991632,
     "ndcg_practical@10": 0.49462758828368775,
     "ndcg_practical@10_judged_only": 0.49462758828368775,
     "precision_practical@10": 0.24666666666666667,
     "recall_practical@10": 0.6164682539682539,
     "ndcg_qualified@5": 0.5667054147064644,
     "ndcg_qualified@10": 0.6115074026799505,
     "ndcg_qualified@10_judged_only": 0.6115074026799505,
     "precision_qualified@10": 0.22666666666666666,
     "recall_qualified@10": 0.6136446886446886,
     "ndcg_fit@5": 0.49326647217487374,
     "ndcg_fit@10": 0.5050593459696785,
     "ndcg_fit@10_judged_only": 0.5050593459696785,
     "precision_fit@10": 0.23333333333333334,
     "recall_fit@10": 0.6844932844932845,
     "unjudged@10": 0.0
    },
    "weighted": {
     "ndcg_role@5": 0.7613804112104315,
     "ndcg_role@10": 0.7529457830339151,
     "ndcg_role@10_judged_only": 0.7529457830339151,
     "precision_role@10": 0.5,
     "recall_role@10": 0.6567624967624968,
     "ndcg_practical@5": 0.624812035646294,
     "ndcg_practical@10": 0.6497232221633926,
     "ndcg_practical@10_judged_only": 0.6497232221633926,
     "precision_practical@10": 0.3333333333333333,
     "recall_practical@10": 0.8017857142857142,
     "ndcg_qualified@5": 0.6154324565875071,
     "ndcg_qualified@10": 0.6769408808420213,
     "ndcg_qualified@10_judged_only": 0.6769408808420213,
     "precision_qualified@10": 0.26,
     "recall_qualified@10": 0.7273809523809524,
     "ndcg_fit@5": 0.6214600691956881,
     "ndcg_fit@10": 0.6472559846806012,
     "ndcg_fit@10_judged_only": 0.6472559846806012,
     "precision_fit@10": 0.30666666666666664,
     "recall_fit@10": 0.8080586080586081,
     "unjudged@10": 0.0
    },
    "weighted, unknown = 0": {
     "ndcg_role@5": 0.744108898883775,
     "ndcg_role@10": 0.7309407930126939,
     "ndcg_role@10_judged_only": 0.7309407930126939,
     "precision_role@10": 0.4533333333333333,
     "recall_role@10": 0.6116576016576016,
     "ndcg_practical@5": 0.537996545069521,
     "ndcg_practical@10": 0.6048867159347302,
     "ndcg_practical@10_judged_only": 0.6048867159347302,
     "precision_practical@10": 0.29333333333333333,
     "recall_practical@10": 0.7363095238095239,
     "ndcg_qualified@5": 0.650965563967245,
     "ndcg_qualified@10": 0.6971710432805907,
     "ndcg_qualified@10_judged_only": 0.6971710432805907,
     "precision_qualified@10": 0.26,
     "recall_qualified@10": 0.7216117216117216,
     "ndcg_fit@5": 0.49459419488707995,
     "ndcg_fit@10": 0.5798732618316949,
     "ndcg_fit@10_judged_only": 0.5798732618316949,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7247252747252747,
     "unjudged@10": 0.0
    },
    "weighted, unknown left out": {
     "ndcg_role@5": 0.7566522044116316,
     "ndcg_role@10": 0.7429318951507166,
     "ndcg_role@10_judged_only": 0.7429318951507166,
     "precision_role@10": 0.49333333333333335,
     "recall_role@10": 0.6263351463351463,
     "ndcg_practical@5": 0.643721472094521,
     "ndcg_practical@10": 0.6571099957863165,
     "ndcg_practical@10_judged_only": 0.6571099957863165,
     "precision_practical@10": 0.33999999999999997,
     "recall_practical@10": 0.7472222222222221,
     "ndcg_qualified@5": 0.5864387465773423,
     "ndcg_qualified@10": 0.6553948972522762,
     "ndcg_qualified@10_judged_only": 0.6553948972522762,
     "precision_qualified@10": 0.24000000000000002,
     "recall_qualified@10": 0.7394688644688644,
     "ndcg_fit@5": 0.638963124252348,
     "ndcg_fit@10": 0.6682920744178337,
     "ndcg_fit@10_judged_only": 0.6682920744178337,
     "precision_fit@10": 0.3266666666666667,
     "recall_fit@10": 0.839041514041514,
     "unjudged@10": 0.0
    },
    "without semantic": {
     "ndcg_role@5": 0.22483399204813875,
     "ndcg_role@10": 0.22340953535072186,
     "ndcg_role@10_judged_only": 0.22340953535072186,
     "precision_role@10": 0.1,
     "recall_role@10": 0.10338772338772338,
     "ndcg_practical@5": 0.2223107305460806,
     "ndcg_practical@10": 0.25810282013388625,
     "ndcg_practical@10_judged_only": 0.25810282013388625,
     "precision_practical@10": 0.09333333333333332,
     "recall_practical@10": 0.1976190476190476,
     "ndcg_qualified@5": 0.1926960404776297,
     "ndcg_qualified@10": 0.21992420563478332,
     "ndcg_qualified@10_judged_only": 0.21992420563478332,
     "precision_qualified@10": 0.07333333333333333,
     "recall_qualified@10": 0.157967032967033,
     "ndcg_fit@5": 0.21979655345610627,
     "ndcg_fit@10": 0.26658766121304683,
     "ndcg_fit@10_judged_only": 0.26658766121304683,
     "precision_fit@10": 0.08666666666666667,
     "recall_fit@10": 0.17847985347985346,
     "unjudged@10": 0.0
    },
    "without required_skills": {
     "ndcg_role@5": 0.7696528383800205,
     "ndcg_role@10": 0.7345938213672892,
     "ndcg_role@10_judged_only": 0.7345938213672892,
     "precision_role@10": 0.47333333333333333,
     "recall_role@10": 0.6145402745402746,
     "ndcg_practical@5": 0.648264314419144,
     "ndcg_practical@10": 0.6433319579968957,
     "ndcg_practical@10_judged_only": 0.6433319579968957,
     "precision_practical@10": 0.32,
     "recall_practical@10": 0.7224206349206349,
     "ndcg_qualified@5": 0.6206652144822853,
     "ndcg_qualified@10": 0.6632553847022921,
     "ndcg_qualified@10_judged_only": 0.6632553847022921,
     "precision_qualified@10": 0.24666666666666667,
     "recall_qualified@10": 0.6966117216117216,
     "ndcg_fit@5": 0.6459573147593871,
     "ndcg_fit@10": 0.6498077943604186,
     "ndcg_fit@10_judged_only": 0.6498077943604186,
     "precision_fit@10": 0.3,
     "recall_fit@10": 0.7995115995115996,
     "unjudged@10": 0.0
    },
    "without preferred_skills": {
     "ndcg_role@5": 0.7613804112104315,
     "ndcg_role@10": 0.7536147005006504,
     "ndcg_role@10_judged_only": 0.7536147005006504,
     "precision_role@10": 0.5,
     "recall_role@10": 0.6567624967624968,
     "ndcg_practical@5": 0.6164671062770214,
     "ndcg_practical@10": 0.6454546478416666,
     "ndcg_practical@10_judged_only": 0.6454546478416666,
     "precision_practical@10": 0.3333333333333333,
     "recall_practical@10": 0.8017857142857142,
     "ndcg_qualified@5": 0.6098691703413254,
     "ndcg_qualified@10": 0.6721502634477601,
     "ndcg_qualified@10_judged_only": 0.6721502634477601,
     "precision_qualified@10": 0.26,
     "recall_qualified@10": 0.7273809523809524,
     "ndcg_fit@5": 0.6131151398264155,
     "ndcg_fit@10": 0.6421074143104539,
     "ndcg_fit@10_judged_only": 0.6421074143104539,
     "precision_fit@10": 0.30666666666666664,
     "recall_fit@10": 0.8080586080586081,
     "unjudged@10": 0.0
    },
    "without seniority": {
     "ndcg_role@5": 0.7459913169004909,
     "ndcg_role@10": 0.7451591959164686,
     "ndcg_role@10_judged_only": 0.7451591959164686,
     "precision_role@10": 0.5133333333333333,
     "recall_role@10": 0.6832375032375032,
     "ndcg_practical@5": 0.6350952067133899,
     "ndcg_practical@10": 0.648661924404049,
     "ndcg_practical@10_judged_only": 0.648661924404049,
     "precision_practical@10": 0.3466666666666667,
     "recall_practical@10": 0.8240079365079366,
     "ndcg_qualified@5": 0.5287961979560013,
     "ndcg_qualified@10": 0.6049927640605824,
     "ndcg_qualified@10_judged_only": 0.6049927640605824,
     "precision_qualified@10": 0.23333333333333334,
     "recall_qualified@10": 0.6625457875457875,
     "ndcg_fit@5": 0.5626902065704754,
     "ndcg_fit@10": 0.5957441608726601,
     "ndcg_fit@10_judged_only": 0.5957441608726601,
     "precision_fit@10": 0.30666666666666664,
     "recall_fit@10": 0.7967338217338218,
     "unjudged@10": 0.0
    },
    "without location": {
     "ndcg_role@5": 0.8551157793902622,
     "ndcg_role@10": 0.8522176706228909,
     "ndcg_role@10_judged_only": 0.8522176706228909,
     "precision_role@10": 0.6066666666666667,
     "recall_role@10": 0.7881701631701631,
     "ndcg_practical@5": 0.41981210214882886,
     "ndcg_practical@10": 0.4628854470212522,
     "ndcg_practical@10_judged_only": 0.4628854470212522,
     "precision_practical@10": 0.28,
     "recall_practical@10": 0.6367063492063493,
     "ndcg_qualified@5": 0.7059667677684021,
     "ndcg_qualified@10": 0.7652412258019552,
     "ndcg_qualified@10_judged_only": 0.7652412258019552,
     "precision_qualified@10": 0.28,
     "recall_qualified@10": 0.8184065934065934,
     "ndcg_fit@5": 0.43274758792344264,
     "ndcg_fit@10": 0.48395294273484346,
     "ndcg_fit@10_judged_only": 0.48395294273484346,
     "precision_fit@10": 0.2733333333333333,
     "recall_fit@10": 0.7287240537240537,
     "unjudged@10": 0.0
    },
    "without salary": {
     "ndcg_role@5": 0.7613804112104315,
     "ndcg_role@10": 0.7529457830339151,
     "ndcg_role@10_judged_only": 0.7529457830339151,
     "precision_role@10": 0.5,
     "recall_role@10": 0.6567624967624968,
     "ndcg_practical@5": 0.624812035646294,
     "ndcg_practical@10": 0.6497232221633926,
     "ndcg_practical@10_judged_only": 0.6497232221633926,
     "precision_practical@10": 0.3333333333333333,
     "recall_practical@10": 0.8017857142857142,
     "ndcg_qualified@5": 0.6154324565875071,
     "ndcg_qualified@10": 0.6769408808420213,
     "ndcg_qualified@10_judged_only": 0.6769408808420213,
     "precision_qualified@10": 0.26,
     "recall_qualified@10": 0.7273809523809524,
     "ndcg_fit@5": 0.6214600691956881,
     "ndcg_fit@10": 0.6472559846806012,
     "ndcg_fit@10_judged_only": 0.6472559846806012,
     "precision_fit@10": 0.30666666666666664,
     "recall_fit@10": 0.8080586080586081,
     "unjudged@10": 0.0
    },
    "without freshness": {
     "ndcg_role@5": 0.7594575158289039,
     "ndcg_role@10": 0.751380540717703,
     "ndcg_role@10_judged_only": 0.751380540717703,
     "precision_role@10": 0.5,
     "recall_role@10": 0.6567624967624968,
     "ndcg_practical@5": 0.6228891402647663,
     "ndcg_practical@10": 0.6479280046533091,
     "ndcg_practical@10_judged_only": 0.6479280046533091,
     "precision_practical@10": 0.3333333333333333,
     "recall_practical@10": 0.8017857142857142,
     "ndcg_qualified@5": 0.6132636554867851,
     "ndcg_qualified@10": 0.6707811843378217,
     "ndcg_qualified@10_judged_only": 0.6707811843378217,
     "precision_qualified@10": 0.2533333333333333,
     "recall_qualified@10": 0.7081501831501831,
     "ndcg_fit@5": 0.6192275447118031,
     "ndcg_fit@10": 0.6454308880113501,
     "ndcg_fit@10_judged_only": 0.6454308880113501,
     "precision_fit@10": 0.30666666666666664,
     "recall_fit@10": 0.8080586080586081,
     "unjudged@10": 0.0
    },
    "similarity only": {
     "ndcg_role@5": 0.8366553880944345,
     "ndcg_role@10": 0.8244092741457466,
     "ndcg_role@10_judged_only": 0.8244092741457466,
     "precision_role@10": 0.5933333333333334,
     "recall_role@10": 0.772871017871018,
     "ndcg_practical@5": 0.432827054101486,
     "ndcg_practical@10": 0.4514566629076101,
     "ndcg_practical@10_judged_only": 0.4514566629076101,
     "precision_practical@10": 0.26666666666666666,
     "recall_practical@10": 0.5867063492063492,
     "ndcg_qualified@5": 0.6234466685698703,
     "ndcg_qualified@10": 0.6608337626444869,
     "ndcg_qualified@10_judged_only": 0.6608337626444869,
     "precision_qualified@10": 0.23333333333333334,
     "recall_qualified@10": 0.6651098901098902,
     "ndcg_fit@5": 0.4278753937641754,
     "ndcg_fit@10": 0.4532323022169169,
     "ndcg_fit@10_judged_only": 0.4532323022169169,
     "precision_fit@10": 0.25333333333333335,
     "recall_fit@10": 0.6748778998778999,
     "unjudged@10": 0.0
    },
    "similarity + skills": {
     "ndcg_role@5": 0.8280643278603789,
     "ndcg_role@10": 0.8361266812282487,
     "ndcg_role@10_judged_only": 0.8361266812282487,
     "precision_role@10": 0.6066666666666667,
     "recall_role@10": 0.8007057757057757,
     "ndcg_practical@5": 0.40674348594139575,
     "ndcg_practical@10": 0.46331287963487083,
     "ndcg_practical@10_judged_only": 0.46331287963487083,
     "precision_practical@10": 0.2866666666666667,
     "recall_practical@10": 0.6813492063492063,
     "ndcg_qualified@5": 0.6251798401974172,
     "ndcg_qualified@10": 0.6654506512191315,
     "ndcg_qualified@10_judged_only": 0.6654506512191315,
     "precision_qualified@10": 0.24000000000000002,
     "recall_qualified@10": 0.6818681318681319,
     "ndcg_fit@5": 0.3950513264454308,
     "ndcg_fit@10": 0.44851127531225204,
     "ndcg_fit@10_judged_only": 0.44851127531225204,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.6902625152625153,
     "unjudged@10": 0.0
    },
    "similarity + preferences": {
     "ndcg_role@5": 0.7457972843947608,
     "ndcg_role@10": 0.7276957666804855,
     "ndcg_role@10_judged_only": 0.7276957666804855,
     "precision_role@10": 0.49333333333333335,
     "recall_role@10": 0.6632375032375033,
     "ndcg_practical@5": 0.669752404099998,
     "ndcg_practical@10": 0.6571090397127601,
     "ndcg_practical@10_judged_only": 0.6571090397127601,
     "precision_practical@10": 0.3466666666666667,
     "recall_practical@10": 0.8240079365079366,
     "ndcg_qualified@5": 0.5315665122414635,
     "ndcg_qualified@10": 0.587629024022889,
     "ndcg_qualified@10_judged_only": 0.587629024022889,
     "precision_qualified@10": 0.22,
     "recall_qualified@10": 0.6317765567765569,
     "ndcg_fit@5": 0.6089914545239623,
     "ndcg_fit@10": 0.6085290502402106,
     "ndcg_fit@10_judged_only": 0.6085290502402106,
     "precision_fit@10": 0.30666666666666664,
     "recall_fit@10": 0.7967338217338218,
     "unjudged@10": 0.0
    },
    "similarity + skills + level": {
     "ndcg_role@5": 0.8531928840087345,
     "ndcg_role@10": 0.8495382697131969,
     "ndcg_role@10_judged_only": 0.8495382697131969,
     "precision_role@10": 0.6066666666666667,
     "recall_role@10": 0.7904428904428904,
     "ndcg_practical@5": 0.4178892067673011,
     "ndcg_practical@10": 0.4733547107775354,
     "ndcg_practical@10_judged_only": 0.4733547107775354,
     "precision_practical@10": 0.2866666666666667,
     "recall_practical@10": 0.672420634920635,
     "ndcg_qualified@5": 0.704842933458529,
     "ndcg_qualified@10": 0.761541659696774,
     "ndcg_qualified@10_judged_only": 0.761541659696774,
     "precision_qualified@10": 0.2733333333333333,
     "recall_qualified@10": 0.8087912087912088,
     "ndcg_fit@5": 0.4305150634395577,
     "ndcg_fit@10": 0.4940566493991992,
     "ndcg_fit@10_judged_only": 0.4940566493991992,
     "precision_fit@10": 0.28,
     "recall_fit@10": 0.7671855921855921,
     "unjudged@10": 0.0
    }
   }
  },
  "all": {
   "profiles": 25,
   "systems": {
    "vector": {
     "ndcg_role@5": 0.833480301824722,
     "ndcg_role@10": 0.802366568997913,
     "ndcg_role@10_judged_only": 0.802366568997913,
     "precision_role@10": 0.5760000000000001,
     "recall_role@10": 0.6939271839271839,
     "ndcg_practical@5": 0.41647208750568077,
     "ndcg_practical@10": 0.4157779566705793,
     "ndcg_practical@10_judged_only": 0.4157779566705793,
     "precision_practical@10": 0.228,
     "recall_practical@10": 0.5606280193236715,
     "ndcg_qualified@5": 0.6525312967884895,
     "ndcg_qualified@10": 0.6596737684220867,
     "ndcg_qualified@10_judged_only": 0.6596737684220867,
     "precision_qualified@10": 0.136,
     "recall_qualified@10": 0.6554945054945056,
     "ndcg_fit@5": 0.38004692571190624,
     "ndcg_fit@10": 0.3972943275993176,
     "ndcg_fit@10_judged_only": 0.3972943275993176,
     "precision_fit@10": 0.21600000000000003,
     "recall_fit@10": 0.634992784992785,
     "unjudged@10": 0.0
    },
    "original formula": {
     "ndcg_role@5": 0.7282633326419925,
     "ndcg_role@10": 0.6646622971794344,
     "ndcg_role@10_judged_only": 0.6646622971794344,
     "precision_role@10": 0.41600000000000004,
     "recall_role@10": 0.5049937284937285,
     "ndcg_practical@5": 0.5072513670195934,
     "ndcg_practical@10": 0.4955776027407871,
     "ndcg_practical@10_judged_only": 0.4955776027407871,
     "precision_practical@10": 0.22400000000000003,
     "recall_practical@10": 0.611352657004831,
     "ndcg_qualified@5": 0.5911628642696218,
     "ndcg_qualified@10": 0.5767629211905625,
     "ndcg_qualified@10_judged_only": 0.5767629211905625,
     "precision_qualified@10": 0.136,
     "recall_qualified@10": 0.6136446886446886,
     "ndcg_fit@5": 0.4669312084812497,
     "ndcg_fit@10": 0.46969651593535267,
     "ndcg_fit@10_judged_only": 0.46969651593535267,
     "precision_fit@10": 0.20800000000000002,
     "recall_fit@10": 0.6520382395382396,
     "unjudged@10": 0.0
    },
    "weighted": {
     "ndcg_role@5": 0.7448614517395806,
     "ndcg_role@10": 0.7049272578212117,
     "ndcg_role@10_judged_only": 0.7049272578212117,
     "precision_role@10": 0.46799999999999997,
     "recall_role@10": 0.58595004995005,
     "ndcg_practical@5": 0.6155952793993635,
     "ndcg_practical@10": 0.6358001982352138,
     "ndcg_practical@10_judged_only": 0.6358001982352138,
     "precision_practical@10": 0.284,
     "recall_practical@10": 0.7785024154589372,
     "ndcg_qualified@5": 0.6035818946057491,
     "ndcg_qualified@10": 0.6167199241276549,
     "ndcg_qualified@10_judged_only": 0.6167199241276549,
     "precision_qualified@10": 0.156,
     "recall_qualified@10": 0.7273809523809524,
     "ndcg_fit@5": 0.571312394080256,
     "ndcg_fit@10": 0.6108749920768729,
     "ndcg_fit@10_judged_only": 0.6108749920768729,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7818722943722943,
     "unjudged@10": 0.0
    },
    "weighted, unknown = 0": {
     "ndcg_role@5": 0.6785265850869675,
     "ndcg_role@10": 0.6718546089688203,
     "ndcg_role@10_judged_only": 0.6718546089688203,
     "precision_role@10": 0.424,
     "recall_role@10": 0.5481153846153846,
     "ndcg_practical@5": 0.5564949350932097,
     "ndcg_practical@10": 0.5970277646379768,
     "ndcg_practical@10_judged_only": 0.5970277646379768,
     "precision_practical@10": 0.256,
     "recall_practical@10": 0.6951690821256039,
     "ndcg_qualified@5": 0.5662723778130055,
     "ndcg_qualified@10": 0.6053728821778076,
     "ndcg_qualified@10_judged_only": 0.6053728821778076,
     "precision_qualified@10": 0.156,
     "recall_qualified@10": 0.7216117216117216,
     "ndcg_fit@5": 0.4847386019714447,
     "ndcg_fit@10": 0.5452489389742188,
     "ndcg_fit@10_judged_only": 0.5452489389742188,
     "precision_fit@10": 0.228,
     "recall_fit@10": 0.6871753246753246,
     "unjudged@10": 0.0
    },
    "weighted, unknown left out": {
     "ndcg_role@5": 0.7446115782330138,
     "ndcg_role@10": 0.7041999869482283,
     "ndcg_role@10_judged_only": 0.7041999869482283,
     "precision_role@10": 0.47200000000000003,
     "recall_role@10": 0.5762109557109557,
     "ndcg_practical@5": 0.6093055579383443,
     "ndcg_practical@10": 0.6164268347783044,
     "ndcg_practical@10_judged_only": 0.6164268347783044,
     "precision_practical@10": 0.284,
     "recall_practical@10": 0.739855072463768,
     "ndcg_qualified@5": 0.5940487924246409,
     "ndcg_qualified@10": 0.611709256822459,
     "ndcg_qualified@10_judged_only": 0.611709256822459,
     "precision_qualified@10": 0.14400000000000002,
     "recall_qualified@10": 0.7394688644688644,
     "ndcg_fit@5": 0.569099049216579,
     "ndcg_fit@10": 0.601870464039,
     "ndcg_fit@10_judged_only": 0.601870464039,
     "precision_fit@10": 0.268,
     "recall_fit@10": 0.794498556998557,
     "unjudged@10": 0.0
    },
    "without semantic": {
     "ndcg_role@5": 0.19284674675984184,
     "ndcg_role@10": 0.20303634380301894,
     "ndcg_role@10_judged_only": 0.20303634380301894,
     "precision_role@10": 0.09200000000000001,
     "recall_role@10": 0.08824475524475524,
     "ndcg_practical@5": 0.2078545146513737,
     "ndcg_practical@10": 0.2658870870097847,
     "ndcg_practical@10_judged_only": 0.2658870870097847,
     "precision_practical@10": 0.08800000000000001,
     "recall_practical@10": 0.22536231884057972,
     "ndcg_qualified@5": 0.13443223559801612,
     "ndcg_qualified@10": 0.16962484648987788,
     "ndcg_qualified@10_judged_only": 0.16962484648987788,
     "precision_qualified@10": 0.044000000000000004,
     "recall_qualified@10": 0.157967032967033,
     "ndcg_fit@5": 0.20176972689232586,
     "ndcg_fit@10": 0.2781027158638665,
     "ndcg_fit@10_judged_only": 0.2781027158638665,
     "precision_fit@10": 0.08,
     "recall_fit@10": 0.2153138528138528,
     "unjudged@10": 0.0
    },
    "without required_skills": {
     "ndcg_role@5": 0.7499801376828029,
     "ndcg_role@10": 0.7003432861062222,
     "ndcg_role@10_judged_only": 0.7003432861062222,
     "precision_role@10": 0.46,
     "recall_role@10": 0.5675611610611611,
     "ndcg_practical@5": 0.6290961298346902,
     "ndcg_practical@10": 0.625936672231693,
     "ndcg_practical@10_judged_only": 0.625936672231693,
     "precision_practical@10": 0.28,
     "recall_practical@10": 0.735024154589372,
     "ndcg_qualified@5": 0.6133440443203908,
     "ndcg_qualified@10": 0.6189867287250085,
     "ndcg_qualified@10_judged_only": 0.6189867287250085,
     "precision_qualified@10": 0.14800000000000002,
     "recall_qualified@10": 0.6966117216117216,
     "ndcg_fit@5": 0.5914218916895075,
     "ndcg_fit@10": 0.6044505655971438,
     "ndcg_fit@10_judged_only": 0.6044505655971438,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7833152958152958,
     "unjudged@10": 0.0
    },
    "without preferred_skills": {
     "ndcg_role@5": 0.7448614517395806,
     "ndcg_role@10": 0.7053286083012529,
     "ndcg_role@10_judged_only": 0.7053286083012529,
     "precision_role@10": 0.46799999999999997,
     "recall_role@10": 0.58595004995005,
     "ndcg_practical@5": 0.6105883217778001,
     "ndcg_practical@10": 0.6332390536421783,
     "ndcg_practical@10_judged_only": 0.6332390536421783,
     "precision_practical@10": 0.284,
     "recall_practical@10": 0.7785024154589372,
     "ndcg_qualified@5": 0.6002439228580401,
     "ndcg_qualified@10": 0.6138455536910982,
     "ndcg_qualified@10_judged_only": 0.6138455536910982,
     "precision_qualified@10": 0.156,
     "recall_qualified@10": 0.7273809523809524,
     "ndcg_fit@5": 0.5663054364586926,
     "ndcg_fit@10": 0.6077858498547846,
     "ndcg_fit@10_judged_only": 0.6077858498547846,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7818722943722943,
     "unjudged@10": 0.0
    },
    "without seniority": {
     "ndcg_role@5": 0.7391879436561943,
     "ndcg_role@10": 0.7076143956707756,
     "ndcg_role@10_judged_only": 0.7076143956707756,
     "precision_role@10": 0.488,
     "recall_role@10": 0.6046991341991341,
     "ndcg_practical@5": 0.6043962571522962,
     "ndcg_practical@10": 0.6139790405207686,
     "ndcg_practical@10_judged_only": 0.6139790405207686,
     "precision_practical@10": 0.292,
     "recall_practical@10": 0.8089371980676328,
     "ndcg_qualified@5": 0.5493127990774342,
     "ndcg_qualified@10": 0.56840840912204,
     "ndcg_qualified@10_judged_only": 0.56840840912204,
     "precision_qualified@10": 0.14,
     "recall_qualified@10": 0.6625457875457875,
     "ndcg_fit@5": 0.5151889100333588,
     "ndcg_fit@10": 0.5416191887732714,
     "ndcg_fit@10_judged_only": 0.5416191887732714,
     "precision_fit@10": 0.256,
     "recall_fit@10": 0.7686868686868688,
     "unjudged@10": 0.0
    },
    "without location": {
     "ndcg_role@5": 0.8391038071507663,
     "ndcg_role@10": 0.8240522238163851,
     "ndcg_role@10_judged_only": 0.8240522238163851,
     "precision_role@10": 0.592,
     "recall_role@10": 0.7325177600177599,
     "ndcg_practical@5": 0.41461094809895466,
     "ndcg_practical@10": 0.4294951895206409,
     "ndcg_practical@10_judged_only": 0.4294951895206409,
     "precision_practical@10": 0.23600000000000002,
     "recall_practical@10": 0.6073671497584542,
     "ndcg_qualified@5": 0.7083714773268057,
     "ndcg_qualified@10": 0.7366480401042285,
     "ndcg_qualified@10_judged_only": 0.7366480401042285,
     "precision_qualified@10": 0.168,
     "recall_qualified@10": 0.8184065934065934,
     "ndcg_fit@5": 0.3887618867381907,
     "ndcg_fit@10": 0.41867510793144186,
     "ndcg_fit@10_judged_only": 0.41867510793144186,
     "precision_fit@10": 0.22399999999999998,
     "recall_fit@10": 0.6611291486291486,
     "unjudged@10": 0.0
    },
    "without salary": {
     "ndcg_role@5": 0.7483602538065764,
     "ndcg_role@10": 0.7067262023543579,
     "ndcg_role@10_judged_only": 0.7067262023543579,
     "precision_role@10": 0.47200000000000003,
     "recall_role@10": 0.5895864135864136,
     "ndcg_practical@5": 0.6155952793993635,
     "ndcg_practical@10": 0.632645753425868,
     "ndcg_practical@10_judged_only": 0.632645753425868,
     "precision_practical@10": 0.284,
     "recall_practical@10": 0.7785024154589372,
     "ndcg_qualified@5": 0.6088300977062427,
     "ndcg_qualified@10": 0.6195345496021308,
     "ndcg_qualified@10_judged_only": 0.6195345496021308,
     "precision_qualified@10": 0.156,
     "recall_qualified@10": 0.7273809523809524,
     "ndcg_fit@5": 0.571312394080256,
     "ndcg_fit@10": 0.6079671504626725,
     "ndcg_fit@10_judged_only": 0.6079671504626725,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7818722943722943,
     "unjudged@10": 0.0
    },
    "without freshness": {
     "ndcg_role@5": 0.7443346945851733,
     "ndcg_role@10": 0.7072595325369653,
     "ndcg_role@10_judged_only": 0.7072595325369653,
     "precision_role@10": 0.47200000000000003,
     "recall_role@10": 0.5916643356643356,
     "ndcg_practical@5": 0.615128621071978,
     "ndcg_practical@10": 0.6371189761519612,
     "ndcg_practical@10_judged_only": 0.6371189761519612,
     "precision_practical@10": 0.284,
     "recall_practical@10": 0.7785024154589372,
     "ndcg_qualified@5": 0.60322108405708,
     "ndcg_qualified@10": 0.6167073527434079,
     "ndcg_qualified@10_judged_only": 0.6167073527434079,
     "precision_qualified@10": 0.152,
     "recall_qualified@10": 0.7081501831501831,
     "ndcg_fit@5": 0.5706599582914561,
     "ndcg_fit@10": 0.6122840820000058,
     "ndcg_fit@10_judged_only": 0.6122840820000058,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7818722943722943,
     "unjudged@10": 0.0
    },
    "similarity only": {
     "ndcg_role@5": 0.8295851458289164,
     "ndcg_role@10": 0.8002075107129291,
     "ndcg_role@10_judged_only": 0.8002075107129291,
     "precision_role@10": 0.5720000000000001,
     "recall_role@10": 0.697457486957487,
     "ndcg_practical@5": 0.41015120948146483,
     "ndcg_practical@10": 0.41002710225309025,
     "ndcg_practical@10_judged_only": 0.41002710225309025,
     "precision_practical@10": 0.22399999999999998,
     "recall_practical@10": 0.5461352657004831,
     "ndcg_qualified@5": 0.6509379603820483,
     "ndcg_qualified@10": 0.6583335006920094,
     "ndcg_qualified@10_judged_only": 0.6583335006920094,
     "precision_qualified@10": 0.14,
     "recall_qualified@10": 0.6651098901098902,
     "ndcg_fit@5": 0.37372604768769035,
     "ndcg_fit@10": 0.3914943521001589,
     "ndcg_fit@10_judged_only": 0.3914943521001589,
     "precision_fit@10": 0.212,
     "recall_fit@10": 0.6198412698412699,
     "unjudged@10": 0.0
    },
    "similarity + skills": {
     "ndcg_role@5": 0.8145173087473296,
     "ndcg_role@10": 0.8014590867366276,
     "ndcg_role@10_judged_only": 0.8014590867366276,
     "precision_role@10": 0.5760000000000001,
     "recall_role@10": 0.7102733377733378,
     "ndcg_practical@5": 0.393281022605002,
     "ndcg_practical@10": 0.4213519137111036,
     "ndcg_practical@10_judged_only": 0.4213519137111036,
     "precision_practical@10": 0.23199999999999998,
     "recall_practical@10": 0.6152173913043478,
     "ndcg_qualified@5": 0.630562598748658,
     "ndcg_qualified@10": 0.6459152262134047,
     "ndcg_qualified@10_judged_only": 0.6459152262134047,
     "precision_qualified@10": 0.14400000000000002,
     "recall_qualified@10": 0.6818681318681319,
     "ndcg_fit@5": 0.34885205968451705,
     "ndcg_fit@10": 0.3864809492359583,
     "ndcg_fit@10_judged_only": 0.3864809492359583,
     "precision_fit@10": 0.20800000000000002,
     "recall_fit@10": 0.6167568542568542,
     "unjudged@10": 0.0
    },
    "similarity + preferences": {
     "ndcg_role@5": 0.7479448164029341,
     "ndcg_role@10": 0.6966936009059179,
     "ndcg_role@10_judged_only": 0.6966936009059179,
     "precision_role@10": 0.47200000000000003,
     "recall_role@10": 0.590430291930292,
     "ndcg_practical@5": 0.6206439579014467,
     "ndcg_practical@10": 0.6134732612025722,
     "ndcg_practical@10_judged_only": 0.6134732612025722,
     "precision_practical@10": 0.29600000000000004,
     "recall_practical@10": 0.8137681159420289,
     "ndcg_qualified@5": 0.5654818659714203,
     "ndcg_qualified@10": 0.5649155499747169,
     "ndcg_qualified@10_judged_only": 0.5649155499747169,
     "precision_qualified@10": 0.132,
     "recall_qualified@10": 0.6317765567765569,
     "ndcg_fit@5": 0.5370483340947666,
     "ndcg_fit@10": 0.5499250095752587,
     "ndcg_fit@10_judged_only": 0.5499250095752587,
     "precision_fit@10": 0.26,
     "recall_fit@10": 0.7751803751803752,
     "unjudged@10": 0.0
    },
    "similarity + skills + level": {
     "ndcg_role@5": 0.8379500699218496,
     "ndcg_role@10": 0.8226259956951135,
     "ndcg_role@10_judged_only": 0.8226259956951135,
     "precision_role@10": 0.592,
     "recall_role@10": 0.7338813963813964,
     "ndcg_practical@5": 0.413457210870038,
     "ndcg_practical@10": 0.43183738046345865,
     "ndcg_practical@10_judged_only": 0.43183738046345865,
     "precision_practical@10": 0.23600000000000002,
     "recall_practical@10": 0.6146135265700483,
     "ndcg_qualified@5": 0.707697176740882,
     "ndcg_qualified@10": 0.7344432080890191,
     "ndcg_qualified@10_judged_only": 0.7344432080890191,
     "precision_qualified@10": 0.16399999999999998,
     "recall_qualified@10": 0.8087912087912088,
     "ndcg_fit@5": 0.38742237204785973,
     "ndcg_fit@10": 0.42079796461910307,
     "ndcg_fit@10_judged_only": 0.42079796461910307,
     "precision_fit@10": 0.22400000000000003,
     "recall_fit@10": 0.6687049062049062,
     "unjudged@10": 0.0
    }
   }
  }
 },
 "comparisons": {
  "development": {
   "weighted - vector": {
    "role": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.6328994700021565,
     "mean_b": 0.7745910048419409,
     "difference": -0.14169153483978442,
     "ci95": [
      -0.18441342474517827,
      -0.09379745620368773
     ],
     "relative": -0.18292432258324157,
     "wins_ties_losses": [
      1,
      0,
      9
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.6149156623429458,
     "mean_b": 0.3478739568903499,
     "difference": 0.26704170545259587,
     "ci95": [
      0.1282039368269112,
      0.40292483165407356
     ],
     "relative": 0.7676392560100945,
     "wins_ties_losses": [
      8,
      1,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.5263884890561052,
     "mean_b": 0.6687316398278549,
     "difference": -0.1423431507717496,
     "ci95": [
      -0.21918438640279625,
      -0.06069163602382963
     ],
     "relative": -0.2128554150785981,
     "wins_ties_losses": [
      1,
      0,
      9
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.5563035031712804,
     "mean_b": 0.29867349802266885,
     "difference": 0.25763000514861156,
     "ci95": [
      0.14150904440974443,
      0.3714039852271338
     ],
     "relative": 0.8625807339928695,
     "wins_ties_losses": [
      9,
      1,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "weighted - original formula": {
    "role": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.6328994700021565,
     "mean_b": 0.6358092959782725,
     "difference": -0.002909825976116093,
     "ci95": [
      -0.09334523008449327,
      0.07726607312599336
     ],
     "relative": -0.004576570356114344,
     "wins_ties_losses": [
      6,
      0,
      4
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.6149156623429458,
     "mean_b": 0.49700262442643606,
     "difference": 0.11791303791650971,
     "ci95": [
      0.04955516979433516,
      0.19002307205236407
     ],
     "relative": 0.23724832047433714,
     "wins_ties_losses": [
      9,
      0,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.5263884890561052,
     "mean_b": 0.5246461989564806,
     "difference": 0.0017422900996246354,
     "ci95": [
      -0.1146988895746236,
      0.10976298847986873
     ],
     "relative": 0.003320885776147896,
     "wins_ties_losses": [
      4,
      0,
      6
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.5563035031712804,
     "mean_b": 0.416652270883864,
     "difference": 0.13965123228741644,
     "ci95": [
      0.06927381599302566,
      0.20985489695150883
     ],
     "relative": 0.3351745377294302,
     "wins_ties_losses": [
      8,
      0,
      2
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "original formula - vector": {
    "role": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.6358092959782725,
     "mean_b": 0.7745910048419409,
     "difference": -0.1387817088636683,
     "ci95": [
      -0.21328723310685443,
      -0.06370363547666542
     ],
     "relative": -0.17916772593039265,
     "wins_ties_losses": [
      2,
      0,
      8
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.49700262442643606,
     "mean_b": 0.3478739568903499,
     "difference": 0.14912866753608617,
     "ci95": [
      0.04063156508994194,
      0.27187773387141423
     ],
     "relative": 0.4286859208120935,
     "wins_ties_losses": [
      8,
      1,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.5246461989564806,
     "mean_b": 0.6687316398278549,
     "difference": -0.14408544087137426,
     "ci95": [
      -0.2589656357804384,
      -0.04094422433272592
     ],
     "relative": -0.21546078021441423,
     "wins_ties_losses": [
      2,
      0,
      8
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.416652270883864,
     "mean_b": 0.29867349802266885,
     "difference": 0.11797877286119511,
     "ci95": [
      0.040294411084190684,
      0.21346469217433534
     ],
     "relative": 0.39500917772168964,
     "wins_ties_losses": [
      8,
      2,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   }
  },
  "final": {
   "weighted - vector": {
    "role": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.7529457830339151,
     "mean_b": 0.8208836117685612,
     "difference": -0.06793782873464606,
     "ci95": [
      -0.1214972589017344,
      -0.003275678219870611
     ],
     "relative": -0.08276182854750469,
     "wins_ties_losses": [
      3,
      1,
      11
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6497232221633926,
     "mean_b": 0.461047289857399,
     "difference": 0.18867593230599358,
     "ci95": [
      0.09631793003362737,
      0.2862633360580047
     ],
     "relative": 0.40923336164572327,
     "wins_ties_losses": [
      12,
      1,
      2
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6769408808420213,
     "mean_b": 0.6536351874849078,
     "difference": 0.023305693357113536,
     "ci95": [
      -0.047607252314601854,
      0.10982901803542303
     ],
     "relative": 0.035655506012138696,
     "wins_ties_losses": [
      7,
      1,
      7
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6472559846806012,
     "mean_b": 0.4630415473170835,
     "difference": 0.18421443736351764,
     "ci95": [
      0.09386044272436442,
      0.2829103823233582
     ],
     "relative": 0.3978356552038958,
     "wins_ties_losses": [
      13,
      1,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "weighted - original formula": {
    "role": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.7529457830339151,
     "mean_b": 0.6838976313135422,
     "difference": 0.06904815172037289,
     "ci95": [
      0.0012117538460478731,
      0.13904691265729524
     ],
     "relative": 0.10096270049620455,
     "wins_ties_losses": [
      11,
      0,
      4
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6497232221633926,
     "mean_b": 0.49462758828368775,
     "difference": 0.15509563387970482,
     "ci95": [
      0.06862707967675417,
      0.2553764829579032
     ],
     "relative": 0.31356041909807825,
     "wins_ties_losses": [
      13,
      1,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6769408808420213,
     "mean_b": 0.6115074026799505,
     "difference": 0.06543347816207085,
     "ci95": [
      -0.025184227443174875,
      0.155045492959691
     ],
     "relative": 0.1070035748959155,
     "wins_ties_losses": [
      9,
      1,
      5
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6472559846806012,
     "mean_b": 0.5050593459696785,
     "difference": 0.14219663871092264,
     "ci95": [
      0.058893749902118264,
      0.2419377851547132
     ],
     "relative": 0.28154441620700055,
     "wins_ties_losses": [
      12,
      2,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "original formula - vector": {
    "role": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6838976313135422,
     "mean_b": 0.8208836117685612,
     "difference": -0.13698598045501895,
     "ci95": [
      -0.22853113779847276,
      -0.0427440917157921
     ],
     "relative": -0.16687625199373646,
     "wins_ties_losses": [
      4,
      0,
      11
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.49462758828368775,
     "mean_b": 0.461047289857399,
     "difference": 0.03358029842628874,
     "ci95": [
      -0.07428223104872862,
      0.12944091668179664
     ],
     "relative": 0.07283482446383116,
     "wins_ties_losses": [
      9,
      1,
      5
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.6115074026799505,
     "mean_b": 0.6536351874849078,
     "difference": -0.042127784804957304,
     "ci95": [
      -0.15432156484844997,
      0.07243936761415738
     ],
     "relative": -0.06445152527216112,
     "wins_ties_losses": [
      7,
      0,
      8
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 15,
     "left_out": 0,
     "mean_a": 0.5050593459696785,
     "mean_b": 0.4630415473170835,
     "difference": 0.04201779865259499,
     "ci95": [
      -0.0678552178555045,
      0.14216520423955833
     ],
     "relative": 0.09074304216554863,
     "wins_ties_losses": [
      10,
      1,
      4
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   }
  },
  "all": {
   "weighted - vector": {
    "role": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.7049272578212117,
     "mean_b": 0.802366568997913,
     "difference": -0.09743931117670139,
     "ci95": [
      -0.13681658590450488,
      -0.05193853174717332
     ],
     "relative": -0.12143989411023783,
     "wins_ties_losses": [
      4,
      1,
      20
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.6358001982352138,
     "mean_b": 0.4157779566705793,
     "difference": 0.22002224156463449,
     "ci95": [
      0.13871074651239287,
      0.29917870431983323
     ],
     "relative": 0.5291820743131844,
     "wins_ties_losses": [
      20,
      2,
      3
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.6167199241276549,
     "mean_b": 0.6596737684220867,
     "difference": -0.04295384429443173,
     "ci95": [
      -0.1052065359209332,
      0.025398233024523993
     ],
     "relative": -0.06511376736591423,
     "wins_ties_losses": [
      8,
      1,
      16
     ],
     "interval_excludes_zero": false,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.6108749920768729,
     "mean_b": 0.3972943275993176,
     "difference": 0.2135806644775552,
     "ci95": [
      0.14094718500283304,
      0.2869344605994402
     ],
     "relative": 0.5375880037556369,
     "wins_ties_losses": [
      22,
      2,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    }
   },
   "weighted - original formula": {
    "role": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.7049272578212117,
     "mean_b": 0.6646622971794344,
     "difference": 0.040264960641777287,
     "ci95": [
      -0.015173416862988938,
      0.09539728061572117
     ],
     "relative": 0.06057957674543292,
     "wins_ties_losses": [
      17,
      0,
      8
     ],
     "interval_excludes_zero": false,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.6358001982352138,
     "mean_b": 0.4955776027407871,
     "difference": 0.14022259549442678,
     "ci95": [
      0.08049952591209188,
      0.20871302074146109
     ],
     "relative": 0.28294780619407955,
     "wins_ties_losses": [
      22,
      1,
      2
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.6167199241276549,
     "mean_b": 0.5767629211905625,
     "difference": 0.03995700293709236,
     "ci95": [
      -0.030088835836412833,
      0.11025361128247453
     ],
     "relative": 0.06927803690052149,
     "wins_ties_losses": [
      13,
      1,
      11
     ],
     "interval_excludes_zero": false,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.6108749920768729,
     "mean_b": 0.46969651593535267,
     "difference": 0.14117847614152018,
     "ci95": [
      0.08249824629640554,
      0.20763268513434766
     ],
     "relative": 0.30057382022597645,
     "wins_ties_losses": [
      20,
      2,
      3
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    }
   },
   "original formula - vector": {
    "role": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.6646622971794344,
     "mean_b": 0.802366568997913,
     "difference": -0.1377042718184787,
     "ci95": [
      -0.20027901733355416,
      -0.07411985409424927
     ],
     "relative": -0.17162264373808533,
     "wins_ties_losses": [
      6,
      0,
      19
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "practical": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.4955776027407871,
     "mean_b": 0.4157779566705793,
     "difference": 0.07979964607020772,
     "ci95": [
      -0.000867273266784041,
      0.15918540679724713
     ],
     "relative": 0.1919285156654732,
     "wins_ties_losses": [
      17,
      2,
      6
     ],
     "interval_excludes_zero": false,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "qualified": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.5767629211905625,
     "mean_b": 0.6596737684220867,
     "difference": -0.08291084723152409,
     "ci95": [
      -0.16671243234901176,
      0.0009087772759974943
     ],
     "relative": -0.12568462049028192,
     "wins_ties_losses": [
      9,
      0,
      16
     ],
     "interval_excludes_zero": false,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "fit": {
     "units": 25,
     "left_out": 0,
     "mean_a": 0.46969651593535267,
     "mean_b": 0.3972943275993176,
     "difference": 0.07240218833603504,
     "ci95": [
      -0.001624179237897998,
      0.1451917990130352
     ],
     "relative": 0.1822381627584038,
     "wins_ties_losses": [
      18,
      3,
      4
     ],
     "interval_excludes_zero": false,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    }
   }
  }
 },
 "ablations_all_profiles": {
  "weighted, unknown = 0 - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6718546089688203,
    "mean_b": 0.7049272578212117,
    "difference": -0.03307264885239139,
    "ci95": [
     -0.07440684910465353,
     0.006889345893663832
    ],
    "relative": -0.04691639950852843,
    "wins_ties_losses": [
     11,
     0,
     14
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.5970277646379768,
    "mean_b": 0.6358001982352138,
    "difference": -0.03877243359723699,
    "ci95": [
     -0.0959415997462073,
     0.011846363257465749
    ],
    "relative": -0.06098210366221553,
    "wins_ties_losses": [
     12,
     1,
     12
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6053728821778076,
    "mean_b": 0.6167199241276549,
    "difference": -0.011347041949847324,
    "ci95": [
     -0.055293874674204074,
     0.03468777304048637
    ],
    "relative": -0.018399019564509157,
    "wins_ties_losses": [
     12,
     1,
     12
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.5452489389742188,
    "mean_b": 0.6108749920768729,
    "difference": -0.06562605310265406,
    "ci95": [
     -0.12351268368505439,
     -0.013431867293438522
    ],
    "relative": -0.10742959517713509,
    "wins_ties_losses": [
     9,
     1,
     15
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "weighted, unknown left out - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7041999869482283,
    "mean_b": 0.7049272578212117,
    "difference": -0.0007272708729834876,
    "ci95": [
     -0.022020945021954227,
     0.021600190515170096
    ],
    "relative": -0.001031696341593224,
    "wins_ties_losses": [
     12,
     2,
     11
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6164268347783044,
    "mean_b": 0.6358001982352138,
    "difference": -0.019373363456909362,
    "ci95": [
     -0.0640221109188551,
     0.02057963991450186
    ],
    "relative": -0.030470835823398407,
    "wins_ties_losses": [
     11,
     3,
     11
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.611709256822459,
    "mean_b": 0.6167199241276549,
    "difference": -0.0050106673051958815,
    "ci95": [
     -0.036374976877759924,
     0.026135186211525028
    ],
    "relative": -0.008124704763322554,
    "wins_ties_losses": [
     12,
     4,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.601870464039,
    "mean_b": 0.6108749920768729,
    "difference": -0.009004528037872776,
    "ci95": [
     -0.0523868439506213,
     0.03142853035578734
    ],
    "relative": -0.01474037758078602,
    "wins_ties_losses": [
     9,
     5,
     11
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "without semantic - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.20303634380301894,
    "mean_b": 0.7049272578212117,
    "difference": -0.5018909140181927,
    "ci95": [
     -0.5607548021194474,
     -0.4448893873194845
    ],
    "relative": -0.7119754676098589,
    "wins_ties_losses": [
     0,
     0,
     25
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.2658870870097847,
    "mean_b": 0.6358001982352138,
    "difference": -0.3699131112254291,
    "ci95": [
     -0.4750346524876221,
     -0.2616722357988216
    ],
    "relative": -0.5818071656035879,
    "wins_ties_losses": [
     2,
     0,
     23
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.16962484648987788,
    "mean_b": 0.6167199241276549,
    "difference": -0.447095077637777,
    "ci95": [
     -0.5234285418983609,
     -0.37034038375808903
    ],
    "relative": -0.7249564350790015,
    "wins_ties_losses": [
     0,
     0,
     25
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.2781027158638665,
    "mean_b": 0.6108749920768729,
    "difference": -0.33277227621300637,
    "ci95": [
     -0.45621816576923285,
     -0.1997645212334757
    ],
    "relative": -0.5447469294521883,
    "wins_ties_losses": [
     3,
     0,
     22
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "without required_skills - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7003432861062222,
    "mean_b": 0.7049272578212117,
    "difference": -0.004583971714989425,
    "ci95": [
     -0.023833388323990033,
     0.01593401330691098
    ],
    "relative": -0.006502758496185208,
    "wins_ties_losses": [
     9,
     7,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.625936672231693,
    "mean_b": 0.6358001982352138,
    "difference": -0.009863526003520797,
    "ci95": [
     -0.04301500253061974,
     0.02063672927128933
    ],
    "relative": -0.015513562328069287,
    "wins_ties_losses": [
     6,
     10,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6189867287250085,
    "mean_b": 0.6167199241276549,
    "difference": 0.0022668045973536512,
    "ci95": [
     -0.018956013959632315,
     0.024498995672610407
    ],
    "relative": 0.0036755819111244496,
    "wins_ties_losses": [
     9,
     9,
     7
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6044505655971438,
    "mean_b": 0.6108749920768729,
    "difference": -0.006424426479729045,
    "ci95": [
     -0.03342564979317785,
     0.019929315678018162
    ],
    "relative": -0.01051676130641241,
    "wins_ties_losses": [
     6,
     10,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "without preferred_skills - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7053286083012529,
    "mean_b": 0.7049272578212117,
    "difference": 0.00040135048004116494,
    "ci95": [
     -0.00016943991906069654,
     0.0013665283913069093
    ],
    "relative": 0.000569350206830785,
    "wins_ties_losses": [
     2,
     22,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6332390536421783,
    "mean_b": 0.6358001982352138,
    "difference": -0.002561144593035618,
    "ci95": [
     -0.010598350477313638,
     0.002549365457356496
    ],
    "relative": -0.004028222388329807,
    "wins_ties_losses": [
     3,
     21,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6138455536910982,
    "mean_b": 0.6167199241276549,
    "difference": -0.0028743704365567302,
    "ci95": [
     -0.00857673600071065,
     0.0
    ],
    "relative": -0.0046607387309928455,
    "wins_ties_losses": [
     0,
     23,
     2
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6077858498547846,
    "mean_b": 0.6108749920768729,
    "difference": -0.003089142222088308,
    "ci95": [
     -0.011160746629021652,
     0.0015132694289128068
    ],
    "relative": -0.005056913872977089,
    "wins_ties_losses": [
     3,
     21,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "without seniority - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7076143956707756,
    "mean_b": 0.7049272578212117,
    "difference": 0.002687137849563965,
    "ci95": [
     -0.02987507791065819,
     0.030741518014416814
    ],
    "relative": 0.0038119363661285673,
    "wins_ties_losses": [
     12,
     7,
     6
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6139790405207686,
    "mean_b": 0.6358001982352138,
    "difference": -0.02182115771444529,
    "ci95": [
     -0.08011360285230847,
     0.024480063314907728
    ],
    "relative": -0.03432077840650903,
    "wins_ties_losses": [
     10,
     6,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.56840840912204,
    "mean_b": 0.6167199241276549,
    "difference": -0.04831151500561478,
    "ci95": [
     -0.09230269791513603,
     -0.009656156533950381
    ],
    "relative": -0.07833623191913414,
    "wins_ties_losses": [
     4,
     6,
     15
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.5416191887732714,
    "mean_b": 0.6108749920768729,
    "difference": -0.06925580330360143,
    "ci95": [
     -0.12477656572872982,
     -0.024469936434668257
    ],
    "relative": -0.11337148222117141,
    "wins_ties_losses": [
     3,
     8,
     14
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "without location - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.8240522238163851,
    "mean_b": 0.7049272578212117,
    "difference": 0.11912496599517336,
    "ci95": [
     0.08431681074241046,
     0.15527442937552707
    ],
    "relative": 0.1689890193257169,
    "wins_ties_losses": [
     21,
     3,
     1
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.4294951895206409,
    "mean_b": 0.6358001982352138,
    "difference": -0.20630500871457294,
    "ci95": [
     -0.27463474878588306,
     -0.1385517640788913
    ],
    "relative": -0.32448088139514947,
    "wins_ties_losses": [
     2,
     4,
     19
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7366480401042285,
    "mean_b": 0.6167199241276549,
    "difference": 0.11992811597657349,
    "ci95": [
     0.06482587255040567,
     0.17700400852323395
    ],
    "relative": 0.19446123156505896,
    "wins_ties_losses": [
     20,
     3,
     2
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.41867510793144186,
    "mean_b": 0.6108749920768729,
    "difference": -0.19219988414543102,
    "ci95": [
     -0.26128340553305746,
     -0.12194644748774368
    ],
    "relative": -0.3146304671795182,
    "wins_ties_losses": [
     2,
     4,
     19
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "without salary - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7067262023543579,
    "mean_b": 0.7049272578212117,
    "difference": 0.001798944533146254,
    "ci95": [
     -0.002342998394652933,
     0.007739831994091695
    ],
    "relative": 0.00255195768526022,
    "wins_ties_losses": [
     1,
     23,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.632645753425868,
    "mean_b": 0.6358001982352138,
    "difference": -0.0031544448093457646,
    "ci95": [
     -0.009463334428037293,
     0.0
    ],
    "relative": -0.004961377517813828,
    "wins_ties_losses": [
     0,
     24,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6195345496021308,
    "mean_b": 0.6167199241276549,
    "difference": 0.0028146254744758938,
    "ci95": [
     0.0,
     0.008174082476909855
    ],
    "relative": 0.004563863375189569,
    "wins_ties_losses": [
     2,
     23,
     0
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6079671504626725,
    "mean_b": 0.6108749920768729,
    "difference": -0.0029078416142004084,
    "ci95": [
     -0.008723524842601225,
     0.0
    ],
    "relative": -0.004760125478887641,
    "wins_ties_losses": [
     0,
     24,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "without freshness - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7072595325369653,
    "mean_b": 0.7049272578212117,
    "difference": 0.0023322747157536795,
    "ci95": [
     -0.0023074541987227627,
     0.009325500653398872
    ],
    "relative": 0.0033085324618631878,
    "wins_ties_losses": [
     3,
     19,
     3
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6371189761519612,
    "mean_b": 0.6358001982352138,
    "difference": 0.0013187779167474001,
    "ci95": [
     -0.0023648670663971804,
     0.005830856307657994
    ],
    "relative": 0.0020742018017734544,
    "wins_ties_losses": [
     4,
     19,
     2
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6167073527434079,
    "mean_b": 0.6167199241276549,
    "difference": -1.2571384246944373e-05,
    "ci95": [
     -0.008015041200634945,
     0.009008695741013619
    ],
    "relative": -2.0384268052838555e-05,
    "wins_ties_losses": [
     3,
     19,
     3
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6122840820000058,
    "mean_b": 0.6108749920768729,
    "difference": 0.0014090899231330401,
    "ci95": [
     -0.00278497644976313,
     0.006282188783233255
    ],
    "relative": 0.0023066747557341804,
    "wins_ties_losses": [
     4,
     19,
     2
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "similarity only - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.8002075107129291,
    "mean_b": 0.7049272578212117,
    "difference": 0.09528025289171747,
    "ci95": [
     0.050365866604822146,
     0.13427959888493646
    ],
    "relative": 0.13516324107853278,
    "wins_ties_losses": [
     21,
     1,
     3
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.41002710225309025,
    "mean_b": 0.6358001982352138,
    "difference": -0.22577309598212358,
    "ci95": [
     -0.3015545430136656,
     -0.14917560678152303
    ],
    "relative": -0.35510070083148826,
    "wins_ties_losses": [
     3,
     1,
     21
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6583335006920094,
    "mean_b": 0.6167199241276549,
    "difference": 0.04161357656435451,
    "ci95": [
     -0.026833845856462268,
     0.10344362262434252
    ],
    "relative": 0.06747564807998795,
    "wins_ties_losses": [
     17,
     1,
     7
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.3914943521001589,
    "mean_b": 0.6108749920768729,
    "difference": -0.21938063997671386,
    "ci95": [
     -0.28850914170844427,
     -0.15037432286635766
    ],
    "relative": -0.35912525937730133,
    "wins_ties_losses": [
     1,
     1,
     23
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "similarity + skills - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.8014590867366276,
    "mean_b": 0.7049272578212117,
    "difference": 0.096531828915416,
    "ci95": [
     0.054552158323777605,
     0.13444908698815305
    ],
    "relative": 0.13693870941205544,
    "wins_ties_losses": [
     19,
     2,
     4
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.4213519137111036,
    "mean_b": 0.6358001982352138,
    "difference": -0.21444828452411024,
    "ci95": [
     -0.28801558046189224,
     -0.14132172228576473
    ],
    "relative": -0.3372887978320121,
    "wins_ties_losses": [
     3,
     2,
     20
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6459152262134047,
    "mean_b": 0.6167199241276549,
    "difference": 0.02919530208574983,
    "ci95": [
     -0.028648901279535982,
     0.08422965734546743
    ],
    "relative": 0.04733964469697706,
    "wins_ties_losses": [
     15,
     1,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.3864809492359583,
    "mean_b": 0.6108749920768729,
    "difference": -0.22439404284091452,
    "ci95": [
     -0.29289844570772083,
     -0.15689570746626816
    ],
    "relative": -0.36733218048100524,
    "wins_ties_losses": [
     1,
     2,
     22
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "similarity + preferences - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6966936009059179,
    "mean_b": 0.7049272578212117,
    "difference": -0.00823365691529377,
    "ci95": [
     -0.047753290378023144,
     0.025178094019421945
    ],
    "relative": -0.011680151141753756,
    "wins_ties_losses": [
     11,
     3,
     11
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6134732612025722,
    "mean_b": 0.6358001982352138,
    "difference": -0.022326937032641655,
    "ci95": [
     -0.0838693363106794,
     0.027051791706169052
    ],
    "relative": -0.03511627881622934,
    "wins_ties_losses": [
     11,
     3,
     11
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.5649155499747169,
    "mean_b": 0.6167199241276549,
    "difference": -0.05180437415293789,
    "ci95": [
     -0.10648904970355433,
     -0.00555407676097458
    ],
    "relative": -0.08399983870508926,
    "wins_ties_losses": [
     7,
     3,
     15
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.5499250095752587,
    "mean_b": 0.6108749920768729,
    "difference": -0.06094998250161415,
    "ci95": [
     -0.1133396464680479,
     -0.018297445876288086
    ],
    "relative": -0.09977488568388501,
    "wins_ties_losses": [
     5,
     4,
     16
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  },
  "similarity + skills + level - weighted": {
   "role": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.8226259956951135,
    "mean_b": 0.7049272578212117,
    "difference": 0.11769873787390192,
    "ci95": [
     0.08238856092790671,
     0.15456817573636245
    ],
    "relative": 0.16696579195658434,
    "wins_ties_losses": [
     21,
     2,
     2
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "practical": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.43183738046345865,
    "mean_b": 0.6358001982352138,
    "difference": -0.20396281777175523,
    "ci95": [
     -0.2740777381807492,
     -0.13420824668232978
    ],
    "relative": -0.32079703393911074,
    "wins_ties_losses": [
     2,
     3,
     20
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "qualified": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7344432080890191,
    "mean_b": 0.6167199241276549,
    "difference": 0.11772328396136421,
    "ci95": [
     0.06252608498250616,
     0.17492524043783877
    ],
    "relative": 0.1908861370546489,
    "wins_ties_losses": [
     20,
     2,
     3
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "fit": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.42079796461910307,
    "mean_b": 0.6108749920768729,
    "difference": -0.1900770274577698,
    "ci95": [
     -0.26075353914161925,
     -0.11871766595462901
    ],
    "relative": -0.3111553589901261,
    "wins_ties_losses": [
     2,
     3,
     20
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   }
  }
 },
 "facts_in_top10": {
  "vector": {
   "other_profession": 0.14400000000000002,
   "place_bad": 0.62,
   "pay_bad": 0.0,
   "level_off": 0.132,
   "skills_no": 0.096,
   "place_unknown": 0.068
  },
  "original formula": {
   "other_profession": 0.276,
   "place_bad": 0.46,
   "pay_bad": 0.0,
   "level_off": 0.10400000000000001,
   "skills_no": 0.172,
   "place_unknown": 0.032
  },
  "weighted": {
   "other_profession": 0.252,
   "place_bad": 0.28800000000000003,
   "pay_bad": 0.0,
   "level_off": 0.1,
   "skills_no": 0.156,
   "place_unknown": 0.052000000000000005
  }
 },
 "diversity": {
  "vector": {
   "catalogue_coverage": 0.15828524319868095,
   "distinct_share": 0.768,
   "repetition": 0.23199999999999998,
   "companies_in_10": 8.48
  },
  "original formula": {
   "catalogue_coverage": 0.14591920857378401,
   "distinct_share": 0.708,
   "repetition": 0.29200000000000004,
   "companies_in_10": 9.0
  },
  "weighted": {
   "catalogue_coverage": 0.1549876339653751,
   "distinct_share": 0.752,
   "repetition": 0.248,
   "companies_in_10": 9.0
  },
  "weighted, unknown = 0": {
   "catalogue_coverage": 0.1442704039571311,
   "distinct_share": 0.7,
   "repetition": 0.30000000000000004,
   "companies_in_10": 9.12
  },
  "weighted, unknown left out": {
   "catalogue_coverage": 0.15169002473206925,
   "distinct_share": 0.736,
   "repetition": 0.264,
   "companies_in_10": 8.84
  },
  "without semantic": {
   "catalogue_coverage": 0.13849958779884583,
   "distinct_share": 0.672,
   "repetition": 0.32799999999999996,
   "companies_in_10": 8.96
  },
  "without required_skills": {
   "catalogue_coverage": 0.14921681780708987,
   "distinct_share": 0.724,
   "repetition": 0.276,
   "companies_in_10": 8.96
  },
  "without preferred_skills": {
   "catalogue_coverage": 0.1549876339653751,
   "distinct_share": 0.752,
   "repetition": 0.248,
   "companies_in_10": 9.0
  },
  "without seniority": {
   "catalogue_coverage": 0.14674361088211046,
   "distinct_share": 0.712,
   "repetition": 0.28800000000000003,
   "companies_in_10": 9.04
  },
  "without location": {
   "catalogue_coverage": 0.1640560593569662,
   "distinct_share": 0.796,
   "repetition": 0.20399999999999996,
   "companies_in_10": 8.76
  },
  "without salary": {
   "catalogue_coverage": 0.15333882934872217,
   "distinct_share": 0.744,
   "repetition": 0.256,
   "companies_in_10": 9.0
  },
  "without freshness": {
   "catalogue_coverage": 0.1574608408903545,
   "distinct_share": 0.764,
   "repetition": 0.236,
   "companies_in_10": 9.0
  },
  "similarity only": {
   "catalogue_coverage": 0.1574608408903545,
   "distinct_share": 0.764,
   "repetition": 0.236,
   "companies_in_10": 8.84
  },
  "similarity + skills": {
   "catalogue_coverage": 0.15663643858202803,
   "distinct_share": 0.76,
   "repetition": 0.24,
   "companies_in_10": 8.96
  },
  "similarity + preferences": {
   "catalogue_coverage": 0.1442704039571311,
   "distinct_share": 0.7,
   "repetition": 0.30000000000000004,
   "companies_in_10": 9.0
  },
  "similarity + skills + level": {
   "catalogue_coverage": 0.16323165704863973,
   "distinct_share": 0.792,
   "repetition": 0.20799999999999996,
   "companies_in_10": 8.76
  }
 },
 "latency_ms": {
  "vector": {
   "median": 107.67291599950113,
   "p95": 136.65525000033085,
   "calls": 75
  },
  "weighted": {
   "median": 120.81708300138416,
   "p95": 156.3437500008149,
   "calls": 75
  },
  "personalised": {
   "median": 138.17154199932702,
   "p95": 190.64904100014246,
   "calls": 186
  }
 },
 "masking": {
  "location": [
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 18.36,
    "overlap@10": 0.748,
    "ndcg_role": 0.6697743561662047,
    "ndcg_practical": 0.57855327549309,
    "ndcg_qualified": 0.6039415863591201,
    "ndcg_fit": 0.526155461010619
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "production",
    "runs": 25,
    "hidden": 18.36,
    "overlap@10": 0.92,
    "ndcg_role": 0.6995331720130317,
    "ndcg_practical": 0.5886552791982674,
    "ndcg_qualified": 0.6078999959856618,
    "ndcg_fit": 0.5622937320657957
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 18.36,
    "overlap@10": 0.8320000000000001,
    "ndcg_role": 0.7155500172136801,
    "ndcg_practical": 0.5726266193407252,
    "ndcg_qualified": 0.6290082883300903,
    "ndcg_fit": 0.5602485212655218
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 56.4,
    "overlap@10": 0.616,
    "ndcg_role": 0.6805802198449077,
    "ndcg_practical": 0.4873574480547381,
    "ndcg_qualified": 0.6268035216900841,
    "ndcg_fit": 0.4397885740345629
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 25,
    "hidden": 56.4,
    "overlap@10": 0.7440000000000001,
    "ndcg_role": 0.7271813726102888,
    "ndcg_practical": 0.5158878249445062,
    "ndcg_qualified": 0.6369392926100766,
    "ndcg_fit": 0.4898362791396798
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 56.4,
    "overlap@10": 0.6920000000000001,
    "ndcg_role": 0.7085701348118011,
    "ndcg_practical": 0.48762933023478205,
    "ndcg_qualified": 0.6151366798732839,
    "ndcg_fit": 0.47595369060782844
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 49.76,
    "overlap@10": 0.6904,
    "ndcg_role": 0.6415606482257141,
    "ndcg_practical": 0.527214835748462,
    "ndcg_qualified": 0.5736761845819675,
    "ndcg_fit": 0.47808646263519394
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "production",
    "runs": 125,
    "hidden": 49.76,
    "overlap@10": 0.8128,
    "ndcg_role": 0.7043190376401907,
    "ndcg_practical": 0.5620406449120082,
    "ndcg_qualified": 0.6085242201353821,
    "ndcg_fit": 0.5399110188111272
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 49.76,
    "overlap@10": 0.7576,
    "ndcg_role": 0.7107668228114351,
    "ndcg_practical": 0.5371022132528588,
    "ndcg_qualified": 0.6111601119639734,
    "ndcg_fit": 0.5251232606610627
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 99.56,
    "overlap@10": 0.6232000000000001,
    "ndcg_role": 0.6526267675098621,
    "ndcg_practical": 0.49166318836196043,
    "ndcg_qualified": 0.5786874504272516,
    "ndcg_fit": 0.447014565439288
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "production",
    "runs": 125,
    "hidden": 99.56,
    "overlap@10": 0.7064,
    "ndcg_role": 0.7343504508486374,
    "ndcg_practical": 0.5115157299264353,
    "ndcg_qualified": 0.6397429139930592,
    "ndcg_fit": 0.4905758720610442
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 99.56,
    "overlap@10": 0.6584,
    "ndcg_role": 0.7318628348975621,
    "ndcg_practical": 0.4856820357661569,
    "ndcg_qualified": 0.6310100020024342,
    "ndcg_fit": 0.47580603476580047
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 199.04,
    "overlap@10": 0.54,
    "ndcg_role": 0.6678638554289398,
    "ndcg_practical": 0.42000673799516064,
    "ndcg_qualified": 0.5856524321221228,
    "ndcg_fit": 0.3764351805495194
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "production",
    "runs": 25,
    "hidden": 199.04,
    "overlap@10": 0.628,
    "ndcg_role": 0.7790371964026519,
    "ndcg_practical": 0.4398142451403554,
    "ndcg_qualified": 0.6817342480922376,
    "ndcg_fit": 0.41732880261787436
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 199.04,
    "overlap@10": 0.6,
    "ndcg_role": 0.7794600789219059,
    "ndcg_practical": 0.41766517466624214,
    "ndcg_qualified": 0.6823620667572525,
    "ndcg_fit": 0.4112116065337099
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 18.36,
    "overlap@10": 0.7384,
    "ndcg_role": 0.6694577279515822,
    "ndcg_practical": 0.5654880497059912,
    "ndcg_qualified": 0.602062009415215,
    "ndcg_fit": 0.515827823477939
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "production",
    "runs": 125,
    "hidden": 18.36,
    "overlap@10": 0.912,
    "ndcg_role": 0.7042250780475751,
    "ndcg_practical": 0.6033678498057371,
    "ndcg_qualified": 0.6099799885823326,
    "ndcg_fit": 0.5803199238608491
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 18.36,
    "overlap@10": 0.8248,
    "ndcg_role": 0.7020333342004522,
    "ndcg_practical": 0.5778728841531403,
    "ndcg_qualified": 0.6062417663326662,
    "ndcg_fit": 0.5654513515388104
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 56.4,
    "overlap@10": 0.6816,
    "ndcg_role": 0.6541151205407195,
    "ndcg_practical": 0.5292093883464181,
    "ndcg_qualified": 0.5883767362308574,
    "ndcg_fit": 0.47843682478453414
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 125,
    "hidden": 56.4,
    "overlap@10": 0.7888,
    "ndcg_role": 0.7211005408844129,
    "ndcg_practical": 0.5559422408111073,
    "ndcg_qualified": 0.6326208757265843,
    "ndcg_fit": 0.5349634322917495
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 56.4,
    "overlap@10": 0.7312000000000001,
    "ndcg_role": 0.7189666364377338,
    "ndcg_practical": 0.5238285479440963,
    "ndcg_qualified": 0.625992359889097,
    "ndcg_fit": 0.5112309057777298
   }
  ],
  "preferred_skills": [
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 5,
    "hidden": 1.6,
    "overlap@10": 0.76,
    "ndcg_role": 0.6514963388928715,
    "ndcg_practical": 0.6224861736044656,
    "ndcg_qualified": 0.5002262175743504,
    "ndcg_fit": 0.5444317387746961
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "production",
    "runs": 5,
    "hidden": 1.6,
    "overlap@10": 1.0,
    "ndcg_role": 0.7094702188220021,
    "ndcg_practical": 0.7018832555358978,
    "ndcg_qualified": 0.5907312627012868,
    "ndcg_fit": 0.669159357415323
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 5,
    "hidden": 1.6,
    "overlap@10": 0.8,
    "ndcg_role": 0.6735882135065745,
    "ndcg_practical": 0.6597583509913031,
    "ndcg_qualified": 0.5975718957100128,
    "ndcg_fit": 0.6837975492593742
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 22,
    "hidden": 1.9090909090909092,
    "overlap@10": 0.7681818181818181,
    "ndcg_role": 0.6609478197383517,
    "ndcg_practical": 0.5749079239586243,
    "ndcg_qualified": 0.6081173413322677,
    "ndcg_fit": 0.5281737347052731
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 22,
    "hidden": 1.9090909090909092,
    "overlap@10": 1.0,
    "ndcg_role": 0.7006023419811774,
    "ndcg_practical": 0.6135677627931678,
    "ndcg_qualified": 0.6134578682576275,
    "ndcg_fit": 0.58715292243731
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 22,
    "hidden": 1.9090909090909092,
    "overlap@10": 0.8681818181818183,
    "ndcg_role": 0.6985324116635161,
    "ndcg_practical": 0.593378721394751,
    "ndcg_qualified": 0.6042206284567382,
    "ndcg_fit": 0.5774898445600579
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 2.72,
    "overlap@10": 0.776,
    "ndcg_role": 0.6720103360298003,
    "ndcg_practical": 0.5971751886833178,
    "ndcg_qualified": 0.6054414620886638,
    "ndcg_fit": 0.5453522705732022
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "production",
    "runs": 125,
    "hidden": 2.72,
    "overlap@10": 1.0,
    "ndcg_role": 0.7049455944066932,
    "ndcg_practical": 0.6351180220891196,
    "ndcg_qualified": 0.6161543251021354,
    "ndcg_fit": 0.6101577394028304
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 2.72,
    "overlap@10": 0.8776,
    "ndcg_role": 0.7044915327337761,
    "ndcg_practical": 0.6174241662760347,
    "ndcg_qualified": 0.6114036360335972,
    "ndcg_fit": 0.6029935033563224
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 5.52,
    "overlap@10": 0.776,
    "ndcg_role": 0.6719584270094736,
    "ndcg_practical": 0.5971260473348708,
    "ndcg_qualified": 0.6054186021183784,
    "ndcg_fit": 0.5453178267068743
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "production",
    "runs": 125,
    "hidden": 5.52,
    "overlap@10": 1.0,
    "ndcg_role": 0.7051927878003078,
    "ndcg_practical": 0.6327967818064919,
    "ndcg_qualified": 0.6138826539382658,
    "ndcg_fit": 0.6074773743683259
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 5.52,
    "overlap@10": 0.8792000000000001,
    "ndcg_role": 0.70397669825009,
    "ndcg_practical": 0.6172456626872409,
    "ndcg_qualified": 0.6110118737770611,
    "ndcg_fit": 0.6023562816162296
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 11.16,
    "overlap@10": 0.7759999999999999,
    "ndcg_role": 0.6721141540704536,
    "ndcg_practical": 0.5972734713802117,
    "ndcg_qualified": 0.6054871820292348,
    "ndcg_fit": 0.5454211583058578
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "production",
    "runs": 25,
    "hidden": 11.16,
    "overlap@10": 1.0,
    "ndcg_role": 0.7053286083012529,
    "ndcg_practical": 0.6332390536421783,
    "ndcg_qualified": 0.6138455536910982,
    "ndcg_fit": 0.6077858498547846
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 11.16,
    "overlap@10": 0.884,
    "ndcg_role": 0.7045234489947575,
    "ndcg_practical": 0.619015350417872,
    "ndcg_qualified": 0.6107270567888042,
    "ndcg_fit": 0.6042617674263725
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 1.6,
    "overlap@10": 0.76,
    "ndcg_role": 0.6514963388928714,
    "ndcg_practical": 0.6224861736044656,
    "ndcg_qualified": 0.5002262175743504,
    "ndcg_fit": 0.5444317387746961
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "production",
    "runs": 25,
    "hidden": 1.6,
    "overlap@10": 1.0,
    "ndcg_role": 0.7098938186196538,
    "ndcg_practical": 0.7015178089917475,
    "ndcg_qualified": 0.5909631392460846,
    "ndcg_fit": 0.6687939108711726
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 1.6,
    "overlap@10": 0.804,
    "ndcg_role": 0.6750165313104007,
    "ndcg_practical": 0.6612795108455543,
    "ndcg_qualified": 0.5988274761299305,
    "ndcg_fit": 0.6855985524527842
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 110,
    "hidden": 1.9090909090909092,
    "overlap@10": 0.7681818181818182,
    "ndcg_role": 0.6609478197383516,
    "ndcg_practical": 0.5749079239586243,
    "ndcg_qualified": 0.6081173413322676,
    "ndcg_fit": 0.5281737347052731
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 110,
    "hidden": 1.9090909090909092,
    "overlap@10": 1.0,
    "ndcg_role": 0.7005742514231418,
    "ndcg_practical": 0.6160429474316527,
    "ndcg_qualified": 0.6153649670678257,
    "ndcg_fit": 0.5897592196768635
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 110,
    "hidden": 1.9090909090909092,
    "overlap@10": 0.87,
    "ndcg_role": 0.698464164871673,
    "ndcg_practical": 0.5938107088442369,
    "ndcg_qualified": 0.6039469956751414,
    "ndcg_fit": 0.5779632849245989
   }
  ],
  "remote_type": [
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 24,
    "hidden": 3.7083333333333335,
    "overlap@10": 0.7625000000000001,
    "ndcg_role": 0.6623705028157456,
    "ndcg_practical": 0.5807854053785081,
    "ndcg_qualified": 0.5940431041796082,
    "ndcg_fit": 0.5245148224887398
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "production",
    "runs": 24,
    "hidden": 3.7083333333333335,
    "overlap@10": 0.975,
    "ndcg_role": 0.706701677848537,
    "ndcg_practical": 0.6291061339274787,
    "ndcg_qualified": 0.6230027933618661,
    "ndcg_fit": 0.6060620881967559
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 24,
    "hidden": 3.7083333333333335,
    "overlap@10": 0.8541666666666666,
    "ndcg_role": 0.7002308811184531,
    "ndcg_practical": 0.6071135589354171,
    "ndcg_qualified": 0.6099040812598439,
    "ndcg_fit": 0.5951276905385037
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 56.4,
    "overlap@10": 0.7240000000000001,
    "ndcg_role": 0.6792156349580005,
    "ndcg_practical": 0.5293488106025069,
    "ndcg_qualified": 0.6257591145277995,
    "ndcg_fit": 0.4927366767647988
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 25,
    "hidden": 56.4,
    "overlap@10": 0.904,
    "ndcg_role": 0.7226945654987043,
    "ndcg_practical": 0.5708691854709486,
    "ndcg_qualified": 0.6462507627380887,
    "ndcg_fit": 0.5589008920532883
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 56.4,
    "overlap@10": 0.804,
    "ndcg_role": 0.6956956576590412,
    "ndcg_practical": 0.5648480688877295,
    "ndcg_qualified": 0.6086344072165076,
    "ndcg_fit": 0.5544258717531791
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 20.96,
    "overlap@10": 0.748,
    "ndcg_role": 0.6661379224340176,
    "ndcg_practical": 0.557645667122211,
    "ndcg_qualified": 0.5994100736235732,
    "ndcg_fit": 0.5093433287260196
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "production",
    "runs": 125,
    "hidden": 20.96,
    "overlap@10": 0.9464,
    "ndcg_role": 0.7064893836688693,
    "ndcg_practical": 0.6121832771813763,
    "ndcg_qualified": 0.6183019333006186,
    "ndcg_fit": 0.58583851033461
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 20.96,
    "overlap@10": 0.8488000000000001,
    "ndcg_role": 0.6992794656795756,
    "ndcg_practical": 0.5993767519461263,
    "ndcg_qualified": 0.6053437039621661,
    "ndcg_fit": 0.58370717610441
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 41.92,
    "overlap@10": 0.7032,
    "ndcg_role": 0.689708904419304,
    "ndcg_practical": 0.5522661650984663,
    "ndcg_qualified": 0.6179728348166165,
    "ndcg_fit": 0.5083959420340796
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "production",
    "runs": 125,
    "hidden": 41.92,
    "overlap@10": 0.8792000000000001,
    "ndcg_role": 0.727406560736434,
    "ndcg_practical": 0.6145938468302461,
    "ndcg_qualified": 0.6398300491456761,
    "ndcg_fit": 0.5915093794743792
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 41.92,
    "overlap@10": 0.7976,
    "ndcg_role": 0.7074929843830264,
    "ndcg_practical": 0.5907436942409103,
    "ndcg_qualified": 0.6183057979485894,
    "ndcg_fit": 0.5772241421771132
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 83.68,
    "overlap@10": 0.652,
    "ndcg_role": 0.7053413955285621,
    "ndcg_practical": 0.5080250928857261,
    "ndcg_qualified": 0.6496426641291163,
    "ndcg_fit": 0.4806580857319854
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "production",
    "runs": 25,
    "hidden": 83.68,
    "overlap@10": 0.82,
    "ndcg_role": 0.7493460789489272,
    "ndcg_practical": 0.5624105223105598,
    "ndcg_qualified": 0.6745182985787701,
    "ndcg_fit": 0.557485724272472
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 83.68,
    "overlap@10": 0.7440000000000001,
    "ndcg_role": 0.7192873846193628,
    "ndcg_practical": 0.5664106567959589,
    "ndcg_qualified": 0.6341586183581055,
    "ndcg_fit": 0.5603316452061035
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 120,
    "hidden": 3.7083333333333335,
    "overlap@10": 0.7691666666666667,
    "ndcg_role": 0.6661012539220365,
    "ndcg_practical": 0.582838481167478,
    "ndcg_qualified": 0.5985032026318453,
    "ndcg_fit": 0.5292087492761445
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "production",
    "runs": 120,
    "hidden": 3.7083333333333335,
    "overlap@10": 0.9883333333333333,
    "ndcg_role": 0.7008716868543218,
    "ndcg_practical": 0.6227455640403261,
    "ndcg_qualified": 0.6147747529676434,
    "ndcg_fit": 0.5970223329520983
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 120,
    "hidden": 3.7083333333333335,
    "overlap@10": 0.8641666666666666,
    "ndcg_role": 0.7002052596506778,
    "ndcg_practical": 0.6023154312739734,
    "ndcg_qualified": 0.6073735548620061,
    "ndcg_fit": 0.5864352926556047
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 56.4,
    "overlap@10": 0.6968,
    "ndcg_role": 0.6780553020881069,
    "ndcg_practical": 0.5219413597889231,
    "ndcg_qualified": 0.6134010322949385,
    "ndcg_fit": 0.4893439885931748
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 125,
    "hidden": 56.4,
    "overlap@10": 0.8672000000000001,
    "ndcg_role": 0.7265308857601089,
    "ndcg_practical": 0.5827688870943109,
    "ndcg_qualified": 0.6432237983287608,
    "ndcg_fit": 0.5655445009183847
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 56.4,
    "overlap@10": 0.7872,
    "ndcg_role": 0.7063832907797384,
    "ndcg_practical": 0.5793536615885747,
    "ndcg_qualified": 0.6173688304247306,
    "ndcg_fit": 0.5679972675273698
   }
  ],
  "required_skills": [
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 22,
    "hidden": 3.3636363636363638,
    "overlap@10": 0.7681818181818181,
    "ndcg_role": 0.665985076978587,
    "ndcg_practical": 0.5872545737243825,
    "ndcg_qualified": 0.5957100923188295,
    "ndcg_fit": 0.5293341090619895
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "production",
    "runs": 22,
    "hidden": 3.3636363636363638,
    "overlap@10": 0.9863636363636363,
    "ndcg_role": 0.6872818275459522,
    "ndcg_practical": 0.6185252564375732,
    "ndcg_qualified": 0.5997437073509654,
    "ndcg_fit": 0.5859305381459032
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 22,
    "hidden": 3.3636363636363638,
    "overlap@10": 0.8636363636363636,
    "ndcg_role": 0.6958174591623405,
    "ndcg_practical": 0.6053827280685818,
    "ndcg_qualified": 0.6088999854998766,
    "ndcg_fit": 0.5911448112885683
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 5.24,
    "overlap@10": 0.772,
    "ndcg_role": 0.6605137734577439,
    "ndcg_practical": 0.5929842446416497,
    "ndcg_qualified": 0.6009948083332578,
    "ndcg_fit": 0.5474618348632092
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 25,
    "hidden": 5.24,
    "overlap@10": 0.996,
    "ndcg_role": 0.6991742158020691,
    "ndcg_practical": 0.6296362433299098,
    "ndcg_qualified": 0.6167704349991598,
    "ndcg_fit": 0.6116399173882402
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 5.24,
    "overlap@10": 0.88,
    "ndcg_role": 0.7027363945440126,
    "ndcg_practical": 0.6105657807751068,
    "ndcg_qualified": 0.609930185179232,
    "ndcg_fit": 0.5941939921104289
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 6.0,
    "overlap@10": 0.7712,
    "ndcg_role": 0.6694988538026977,
    "ndcg_practical": 0.6045407115524831,
    "ndcg_qualified": 0.6037863022585228,
    "ndcg_fit": 0.5559874329075853
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "production",
    "runs": 125,
    "hidden": 6.0,
    "overlap@10": 0.984,
    "ndcg_role": 0.7020454529814697,
    "ndcg_practical": 0.636802167810089,
    "ndcg_qualified": 0.6146165481827317,
    "ndcg_fit": 0.6122747517240243
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 6.0,
    "overlap@10": 0.8744,
    "ndcg_role": 0.703059449594142,
    "ndcg_practical": 0.6176856456466355,
    "ndcg_qualified": 0.6100826737198433,
    "ndcg_fit": 0.6025364622122322
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 11.88,
    "overlap@10": 0.7607999999999999,
    "ndcg_role": 0.6724233977283087,
    "ndcg_practical": 0.6081044032196188,
    "ndcg_qualified": 0.6098958996116578,
    "ndcg_fit": 0.5653937214287277
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "production",
    "runs": 125,
    "hidden": 11.88,
    "overlap@10": 0.9592,
    "ndcg_role": 0.7008840481233748,
    "ndcg_practical": 0.6283388512364294,
    "ndcg_qualified": 0.61764708274571,
    "ndcg_fit": 0.6089889239523631
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 11.88,
    "overlap@10": 0.8728,
    "ndcg_role": 0.7067329796292411,
    "ndcg_practical": 0.6194602326997793,
    "ndcg_qualified": 0.612236040321582,
    "ndcg_fit": 0.6046879249711
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "pessimistic",
    "runs": 25,
    "hidden": 23.72,
    "overlap@10": 0.7559999999999999,
    "ndcg_role": 0.6699474230423138,
    "ndcg_practical": 0.6118302212041062,
    "ndcg_qualified": 0.6113841680453078,
    "ndcg_fit": 0.5738091193123868
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "production",
    "runs": 25,
    "hidden": 23.72,
    "overlap@10": 0.932,
    "ndcg_role": 0.7003432861062222,
    "ndcg_practical": 0.625936672231693,
    "ndcg_qualified": 0.6189867287250085,
    "ndcg_fit": 0.6044505655971438
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "renormalise",
    "runs": 25,
    "hidden": 23.72,
    "overlap@10": 0.8760000000000001,
    "ndcg_role": 0.7043606310699366,
    "ndcg_practical": 0.6185814998754662,
    "ndcg_qualified": 0.6091916370630261,
    "ndcg_fit": 0.6027978080768928
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 110,
    "hidden": 3.3636363636363638,
    "overlap@10": 0.7709090909090909,
    "ndcg_role": 0.6605454187075211,
    "ndcg_practical": 0.5831384588687796,
    "ndcg_qualified": 0.5899734508174301,
    "ndcg_fit": 0.5258125684601422
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "production",
    "runs": 110,
    "hidden": 3.3636363636363638,
    "overlap@10": 0.9918181818181818,
    "ndcg_role": 0.6915263122746722,
    "ndcg_practical": 0.6245030600235281,
    "ndcg_qualified": 0.6032355954002665,
    "ndcg_fit": 0.5978630043259947
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 110,
    "hidden": 3.3636363636363638,
    "overlap@10": 0.8663636363636363,
    "ndcg_role": 0.694378994772276,
    "ndcg_practical": 0.6027776178037274,
    "ndcg_qualified": 0.6045744014199489,
    "ndcg_fit": 0.5888691093948188
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 125,
    "hidden": 5.24,
    "overlap@10": 0.7696000000000001,
    "ndcg_role": 0.6710146799159028,
    "ndcg_practical": 0.6064427584119955,
    "ndcg_qualified": 0.6045850880682924,
    "ndcg_fit": 0.5579878731620083
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 125,
    "hidden": 5.24,
    "overlap@10": 0.9783999999999999,
    "ndcg_role": 0.7013877014917521,
    "ndcg_practical": 0.6330157707598134,
    "ndcg_qualified": 0.6143160296525338,
    "ndcg_fit": 0.609629856367293
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 125,
    "hidden": 5.24,
    "overlap@10": 0.8776,
    "ndcg_role": 0.703301280791141,
    "ndcg_practical": 0.6163216627787522,
    "ndcg_qualified": 0.6083290769105953,
    "ndcg_fit": 0.6015439293675197
   }
  ],
  "salary": [
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 6,
    "hidden": 10.5,
    "overlap@10": 0.8166666666666668,
    "ndcg_role": 0.6877269137031355,
    "ndcg_practical": 0.6666999597893074,
    "ndcg_qualified": 0.6271863996743258,
    "ndcg_fit": 0.6522795649066065
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 6,
    "hidden": 10.5,
    "overlap@10": 0.9666666666666667,
    "ndcg_role": 0.7306530892274484,
    "ndcg_practical": 0.6496399114088993,
    "ndcg_qualified": 0.6483850706101859,
    "ndcg_fit": 0.6356842955247923
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 6,
    "hidden": 10.5,
    "overlap@10": 0.85,
    "ndcg_role": 0.7224992613977105,
    "ndcg_practical": 0.5750372487206269,
    "ndcg_qualified": 0.6036470723529491,
    "ndcg_fit": 0.5606214212002879
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "pessimistic",
    "runs": 30,
    "hidden": 3.3333333333333335,
    "overlap@10": 0.8,
    "ndcg_role": 0.6619920257238758,
    "ndcg_practical": 0.6957242275082682,
    "ndcg_qualified": 0.6034054962943334,
    "ndcg_fit": 0.6802760055551966
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "production",
    "runs": 30,
    "hidden": 3.3333333333333335,
    "overlap@10": 0.9866666666666667,
    "ndcg_role": 0.7250209388768456,
    "ndcg_practical": 0.6609796566471993,
    "ndcg_qualified": 0.639452642272796,
    "ndcg_fit": 0.6461375401023058
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "renormalise",
    "runs": 30,
    "hidden": 3.3333333333333335,
    "overlap@10": 0.85,
    "ndcg_role": 0.7225866547346568,
    "ndcg_practical": 0.5750372487206269,
    "ndcg_qualified": 0.6036470723529491,
    "ndcg_fit": 0.560621421200288
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "pessimistic",
    "runs": 30,
    "hidden": 6.166666666666667,
    "overlap@10": 0.8066666666666666,
    "ndcg_role": 0.6655592655273748,
    "ndcg_practical": 0.6816141126798018,
    "ndcg_qualified": 0.6033206223469759,
    "ndcg_fit": 0.6664284129075325
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "production",
    "runs": 30,
    "hidden": 6.166666666666667,
    "overlap@10": 0.9733333333333333,
    "ndcg_role": 0.7233987372742381,
    "ndcg_practical": 0.6560349258156248,
    "ndcg_qualified": 0.6392278139840311,
    "ndcg_fit": 0.6415793706138203
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "renormalise",
    "runs": 30,
    "hidden": 6.166666666666667,
    "overlap@10": 0.85,
    "ndcg_role": 0.7226303514031299,
    "ndcg_practical": 0.5750372487206269,
    "ndcg_qualified": 0.6036470723529491,
    "ndcg_fit": 0.560621421200288
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "pessimistic",
    "runs": 6,
    "hidden": 12.166666666666666,
    "overlap@10": 0.8166666666666668,
    "ndcg_role": 0.6877269137031355,
    "ndcg_practical": 0.6666999597893074,
    "ndcg_qualified": 0.6271863996743258,
    "ndcg_fit": 0.6522795649066065
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "production",
    "runs": 6,
    "hidden": 12.166666666666666,
    "overlap@10": 0.9500000000000001,
    "ndcg_role": 0.7306530892274484,
    "ndcg_practical": 0.6496399114088993,
    "ndcg_qualified": 0.6483850706101859,
    "ndcg_fit": 0.6356842955247923
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "renormalise",
    "runs": 6,
    "hidden": 12.166666666666666,
    "overlap@10": 0.85,
    "ndcg_role": 0.7224992613977105,
    "ndcg_practical": 0.5750372487206269,
    "ndcg_qualified": 0.6036470723529491,
    "ndcg_fit": 0.5606214212002879
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 30,
    "hidden": 10.5,
    "overlap@10": 0.8166666666666667,
    "ndcg_role": 0.6806078749291874,
    "ndcg_practical": 0.6662278550749821,
    "ndcg_qualified": 0.6202253542035991,
    "ndcg_fit": 0.6518443676476442
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 30,
    "hidden": 10.5,
    "overlap@10": 0.9600000000000001,
    "ndcg_role": 0.7306530892274485,
    "ndcg_practical": 0.6496399114088993,
    "ndcg_qualified": 0.6483850706101859,
    "ndcg_fit": 0.6356842955247922
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 30,
    "hidden": 10.5,
    "overlap@10": 0.85,
    "ndcg_role": 0.7224992613977105,
    "ndcg_practical": 0.5750372487206269,
    "ndcg_qualified": 0.6036470723529491,
    "ndcg_fit": 0.560621421200288
   }
  ],
  "seniority": [
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 24,
    "hidden": 8.416666666666666,
    "overlap@10": 0.7541666666666668,
    "ndcg_role": 0.6632888332162662,
    "ndcg_practical": 0.5939280389939832,
    "ndcg_qualified": 0.5757426560545028,
    "ndcg_fit": 0.536881192630268
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "production",
    "runs": 24,
    "hidden": 8.416666666666666,
    "overlap@10": 0.9708333333333333,
    "ndcg_role": 0.6927593985997403,
    "ndcg_practical": 0.6183304882513618,
    "ndcg_qualified": 0.5939784967792836,
    "ndcg_fit": 0.5921168243057224
   },
   {
    "kind": "all of German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 24,
    "hidden": 8.416666666666666,
    "overlap@10": 0.8541666666666666,
    "ndcg_role": 0.6901126807102581,
    "ndcg_practical": 0.596164407104605,
    "ndcg_qualified": 0.5915337513545557,
    "ndcg_fit": 0.5792457979799198
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 24,
    "hidden": 31.0,
    "overlap@10": 0.7125,
    "ndcg_role": 0.658514458318185,
    "ndcg_practical": 0.5444957030879053,
    "ndcg_qualified": 0.574831688658453,
    "ndcg_fit": 0.4980422160841851
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 24,
    "hidden": 31.0,
    "overlap@10": 0.9125,
    "ndcg_role": 0.7004912495818355,
    "ndcg_practical": 0.6192352409335976,
    "ndcg_qualified": 0.5937358270707568,
    "ndcg_fit": 0.5856366106778733
   },
   {
    "kind": "all of source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 24,
    "hidden": 31.0,
    "overlap@10": 0.8333333333333334,
    "ndcg_role": 0.684954067331976,
    "ndcg_practical": 0.6045933299622775,
    "ndcg_qualified": 0.5777804715933054,
    "ndcg_fit": 0.5797211525411844
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "pessimistic",
    "runs": 120,
    "hidden": 25.625,
    "overlap@10": 0.7483333333333333,
    "ndcg_role": 0.6739490827398497,
    "ndcg_practical": 0.5724880982432923,
    "ndcg_qualified": 0.5845980895810639,
    "ndcg_fit": 0.5178841674790089
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "production",
    "runs": 120,
    "hidden": 25.625,
    "overlap@10": 0.9433333333333334,
    "ndcg_role": 0.6983635815328447,
    "ndcg_practical": 0.618659345707379,
    "ndcg_qualified": 0.5896811858004767,
    "ndcg_fit": 0.5825302636610854
   },
   {
    "kind": "random",
    "rate": 0.25,
    "strategy": "renormalise",
    "runs": 120,
    "hidden": 25.625,
    "overlap@10": 0.8491666666666667,
    "ndcg_role": 0.6903683315062321,
    "ndcg_practical": 0.5929393299620329,
    "ndcg_qualified": 0.5880603804783798,
    "ndcg_fit": 0.5703916928850632
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "pessimistic",
    "runs": 120,
    "hidden": 51.25,
    "overlap@10": 0.7375,
    "ndcg_role": 0.6678780554221457,
    "ndcg_practical": 0.5824107542984416,
    "ndcg_qualified": 0.5583907403560094,
    "ndcg_fit": 0.5237594227903496
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "production",
    "runs": 120,
    "hidden": 51.25,
    "overlap@10": 0.8966666666666666,
    "ndcg_role": 0.6931253520583013,
    "ndcg_practical": 0.6034296937780523,
    "ndcg_qualified": 0.5768834827209463,
    "ndcg_fit": 0.5568828779173488
   },
   {
    "kind": "random",
    "rate": 0.5,
    "strategy": "renormalise",
    "runs": 120,
    "hidden": 51.25,
    "overlap@10": 0.8258333333333333,
    "ndcg_role": 0.6808950698917511,
    "ndcg_practical": 0.5854051962223632,
    "ndcg_qualified": 0.5716016562288444,
    "ndcg_fit": 0.5484770689274657
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "pessimistic",
    "runs": 24,
    "hidden": 102.54166666666667,
    "overlap@10": 0.7958333333333334,
    "ndcg_role": 0.6881057880670887,
    "ndcg_practical": 0.6301398530110364,
    "ndcg_qualified": 0.5268695538052267,
    "ndcg_fit": 0.551909755620794
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "production",
    "runs": 24,
    "hidden": 102.54166666666667,
    "overlap@10": 0.8375,
    "ndcg_role": 0.6989134188522731,
    "ndcg_practical": 0.6013765905710157,
    "ndcg_qualified": 0.5544029442141862,
    "ndcg_fit": 0.5260017450007062
   },
   {
    "kind": "random",
    "rate": 1.0,
    "strategy": "renormalise",
    "runs": 24,
    "hidden": 102.54166666666667,
    "overlap@10": 0.7916666666666666,
    "ndcg_role": 0.6816925756735409,
    "ndcg_practical": 0.5826641989610173,
    "ndcg_qualified": 0.5559765058265501,
    "ndcg_fit": 0.5251052186690682
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 120,
    "hidden": 8.416666666666666,
    "overlap@10": 0.7566666666666666,
    "ndcg_role": 0.664973160685116,
    "ndcg_practical": 0.5830879995616809,
    "ndcg_qualified": 0.587869429927829,
    "ndcg_fit": 0.5280141087893849
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "production",
    "runs": 120,
    "hidden": 8.416666666666666,
    "overlap@10": 0.9783333333333334,
    "ndcg_role": 0.6932748125480264,
    "ndcg_practical": 0.6216218386222346,
    "ndcg_qualified": 0.5954279289527774,
    "ndcg_fit": 0.5919798992610342
   },
   {
    "kind": "random, as many as German postings",
    "rate": null,
    "strategy": "renormalise",
    "runs": 120,
    "hidden": 8.416666666666666,
    "overlap@10": 0.8641666666666666,
    "ndcg_role": 0.6901364916452657,
    "ndcg_practical": 0.5962743634350437,
    "ndcg_qualified": 0.5933058349905712,
    "ndcg_fit": 0.5797204978183356
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "pessimistic",
    "runs": 120,
    "hidden": 31.0,
    "overlap@10": 0.7391666666666666,
    "ndcg_role": 0.6677978344934014,
    "ndcg_practical": 0.5779655373403458,
    "ndcg_qualified": 0.5754146356418767,
    "ndcg_fit": 0.5200613206302159
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "production",
    "runs": 120,
    "hidden": 31.0,
    "overlap@10": 0.9333333333333333,
    "ndcg_role": 0.6999273037624938,
    "ndcg_practical": 0.6248142780545044,
    "ndcg_qualified": 0.5902044116653119,
    "ndcg_fit": 0.585507875390423
   },
   {
    "kind": "random, as many as source jobicy",
    "rate": null,
    "strategy": "renormalise",
    "runs": 120,
    "hidden": 31.0,
    "overlap@10": 0.8458333333333333,
    "ndcg_role": 0.6905529643306418,
    "ndcg_practical": 0.5950404255708095,
    "ndcg_qualified": 0.5903575763704582,
    "ndcg_fit": 0.5690376988529979
   }
  ]
 },
 "personalisation": {
  "positive": {
   "profiles": 13,
   "runs": 39,
   "excluded_runs": 36,
   "personalised - control, ndcg_role@10": {
    "units": 13,
    "left_out": 0,
    "mean_a": 0.7008442112572706,
    "mean_b": 0.6667404690115398,
    "difference": 0.03410374224573071,
    "ci95": [
     -0.006594463860467128,
     0.07402276859058786
    ],
    "relative": 0.05114995088912242,
    "wins_ties_losses": [
     8,
     0,
     5
    ],
    "interval_excludes_zero": false,
    "too_few_units": true,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_practical@10": {
    "units": 13,
    "left_out": 0,
    "mean_a": 0.6135663674905574,
    "mean_b": 0.5564069931759341,
    "difference": 0.05715937431462319,
    "ci95": [
     0.011185445745378138,
     0.10261570778551042
    ],
    "relative": 0.10272943190084884,
    "wins_ties_losses": [
     9,
     1,
     3
    ],
    "interval_excludes_zero": true,
    "too_few_units": true,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_qualified@10": {
    "units": 13,
    "left_out": 0,
    "mean_a": 0.5159309271407406,
    "mean_b": 0.5388503581069771,
    "difference": -0.022919430966236484,
    "ci95": [
     -0.09609861906010583,
     0.03973471454481132
    ],
    "relative": -0.0425339440188074,
    "wins_ties_losses": [
     6,
     0,
     7
    ],
    "interval_excludes_zero": false,
    "too_few_units": true,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_fit@10": {
    "units": 13,
    "left_out": 0,
    "mean_a": 0.5878296080391017,
    "mean_b": 0.551749930800667,
    "difference": 0.0360796772384347,
    "ci95": [
     -0.004127512067480374,
     0.0770648150743851
    ],
    "relative": 0.06539135797638977,
    "wins_ties_losses": [
     9,
     1,
     3
    ],
    "interval_excludes_zero": false,
    "too_few_units": true,
    "seed": 0,
    "rounds": 10000
   },
   "overlap_with_cold@10": 0.6435897435897435,
   "control_overlap_with_cold@10": 0.7384615384615385,
   "closeness_to_saved": 0.8057406961401017,
   "control_closeness_to_saved": 0.7900221973583386,
   "unjudged@10": 0.0
  },
  "negative": {
   "profiles": 24,
   "runs": 72,
   "excluded_runs": 3,
   "personalised - control, ndcg_role@10": {
    "units": 24,
    "left_out": 0,
    "mean_a": 0.6930702041954361,
    "mean_b": 0.7111854513426222,
    "difference": -0.018115247147186174,
    "ci95": [
     -0.028812214640151015,
     -0.00869323448618019
    ],
    "relative": -0.025471903443731913,
    "wins_ties_losses": [
     4,
     1,
     19
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_practical@10": {
    "units": 24,
    "left_out": 0,
    "mean_a": 0.6663165233808056,
    "mean_b": 0.6643996622003846,
    "difference": 0.0019168611804210353,
    "ci95": [
     -0.007174223224692353,
     0.010008084186871736
    ],
    "relative": 0.0028851025812877446,
    "wins_ties_losses": [
     13,
     2,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_qualified@10": {
    "units": 24,
    "left_out": 0,
    "mean_a": 0.5997656943685485,
    "mean_b": 0.6180886394927717,
    "difference": -0.01832294512422321,
    "ci95": [
     -0.03691892626194102,
     0.00047147102562470483
    ],
    "relative": -0.029644526615567227,
    "wins_ties_losses": [
     6,
     2,
     16
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_fit@10": {
    "units": 24,
    "left_out": 0,
    "mean_a": 0.6415925625898374,
    "mean_b": 0.6394061814876418,
    "difference": 0.0021863811021956216,
    "ci95": [
     -0.004773196888418283,
     0.010487979277415198
    ],
    "relative": 0.0034193931267739535,
    "wins_ties_losses": [
     13,
     4,
     7
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "overlap_with_cold@10": 0.8375,
   "control_overlap_with_cold@10": 0.8625,
   "closeness_to_saved": null,
   "control_closeness_to_saved": null,
   "unjudged@10": 0.0
  },
  "combined": {
   "profiles": 25,
   "runs": 75,
   "excluded_runs": 0,
   "personalised - control, ndcg_role@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.5860786639986985,
    "mean_b": 0.6384632128710256,
    "difference": -0.05238454887232722,
    "ci95": [
     -0.10096836330591907,
     -0.011213381825146014
    ],
    "relative": -0.0820478734189957,
    "wins_ties_losses": [
     10,
     0,
     15
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_practical@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.529571873321298,
    "mean_b": 0.4656696739391468,
    "difference": 0.06390219938215125,
    "ci95": [
     0.009022689894569651,
     0.12013177630042605
    ],
    "relative": 0.13722645677481227,
    "wins_ties_losses": [
     17,
     1,
     7
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_qualified@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.4353770695024846,
    "mean_b": 0.5162005518940751,
    "difference": -0.0808234823915905,
    "ci95": [
     -0.13301095210555952,
     -0.03417964164544573
    ],
    "relative": -0.15657380081254846,
    "wins_ties_losses": [
     7,
     1,
     17
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "personalised - control, ndcg_fit@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.4912247699455762,
    "mean_b": 0.4351754116402439,
    "difference": 0.05604935830533215,
    "ci95": [
     0.0040136750837665314,
     0.11117291960997389
    ],
    "relative": 0.12879716272128838,
    "wins_ties_losses": [
     15,
     2,
     8
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "overlap_with_cold@10": 0.572,
   "control_overlap_with_cold@10": 0.6719999999999999,
   "closeness_to_saved": 0.7787643104078674,
   "control_closeness_to_saved": 0.7642660932657029,
   "unjudged@10": 0.0
  }
 },
 "coverage_comparison": {
  "vector": {
   "after - before, ndcg_role@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.802366568997913,
    "mean_b": 0.802366568997913,
    "difference": 0.0,
    "ci95": [
     0.0,
     0.0
    ],
    "relative": 0.0,
    "wins_ties_losses": [
     0,
     25,
     0
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_practical@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.4157779566705793,
    "mean_b": 0.4157779566705793,
    "difference": 0.0,
    "ci95": [
     0.0,
     0.0
    ],
    "relative": 0.0,
    "wins_ties_losses": [
     0,
     25,
     0
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_qualified@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6596737684220867,
    "mean_b": 0.6596737684220867,
    "difference": 0.0,
    "ci95": [
     0.0,
     0.0
    ],
    "relative": 0.0,
    "wins_ties_losses": [
     0,
     25,
     0
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_fit@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.3972943275993176,
    "mean_b": 0.3972943275993176,
    "difference": 0.0,
    "ci95": [
     0.0,
     0.0
    ],
    "relative": 0.0,
    "wins_ties_losses": [
     0,
     25,
     0
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "lists_changed": 0,
   "top10_with_known_skills": {
    "before": 0.07600000000000001,
    "after": 0.1
   },
   "top10_explained_by_a_matched_skill": {
    "before": 0.04,
    "after": 0.052000000000000005
   }
  },
  "original formula": {
   "after - before, ndcg_role@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6646622971794344,
    "mean_b": 0.660152381017908,
    "difference": 0.004509916161526429,
    "ci95": [
     0.0,
     0.01268147130859326
    ],
    "relative": 0.006831629016580171,
    "wins_ties_losses": [
     2,
     23,
     0
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_practical@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.4955776027407871,
    "mean_b": 0.4960092533571271,
    "difference": -0.0004316506163400469,
    "ci95": [
     -0.0012949518490201406,
     0.0
    ],
    "relative": -0.0008702471040983948,
    "wins_ties_losses": [
     0,
     24,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_qualified@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.5767629211905625,
    "mean_b": 0.5730554407413183,
    "difference": 0.003707480449244218,
    "ci95": [
     0.0,
     0.011122441347732654
    ],
    "relative": 0.006469671493648385,
    "wins_ties_losses": [
     1,
     24,
     0
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_fit@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.46969651593535267,
    "mean_b": 0.4700738128880845,
    "difference": -0.00037729695273176046,
    "ci95": [
     -0.0011318908581952813,
     0.0
    ],
    "relative": -0.0008026334213635244,
    "wins_ties_losses": [
     0,
     24,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "lists_changed": 2,
   "top10_with_known_skills": {
    "before": 0.04800000000000001,
    "after": 0.05600000000000001
   },
   "top10_explained_by_a_matched_skill": {
    "before": 0.04800000000000001,
    "after": 0.05600000000000001
   }
  },
  "weighted": {
   "after - before, ndcg_role@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.7049272578212117,
    "mean_b": 0.70360390640227,
    "difference": 0.001323351418941736,
    "ci95": [
     -0.008003100906264597,
     0.010479018436549081
    ],
    "relative": 0.0018808187488730899,
    "wins_ties_losses": [
     2,
     22,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_practical@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6358001982352138,
    "mean_b": 0.6371889112948135,
    "difference": -0.0013887130595996089,
    "ci95": [
     -0.006751981451667946,
     0.002585842272869119
    ],
    "relative": -0.002179436953442339,
    "wins_ties_losses": [
     1,
     23,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_qualified@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6167199241276549,
    "mean_b": 0.6141939089472033,
    "difference": 0.0025260151804515907,
    "ci95": [
     -0.005090093784896297,
     0.011083352949069947
    ],
    "relative": 0.004112732385740298,
    "wins_ties_losses": [
     2,
     22,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "after - before, ndcg_fit@10": {
    "units": 25,
    "left_out": 0,
    "mean_a": 0.6108749920768729,
    "mean_b": 0.6121948936671913,
    "difference": -0.0013199015903184773,
    "ci95": [
     -0.0065889204608431,
     0.0026292156898876672
    ],
    "relative": -0.0021560153538882965,
    "wins_ties_losses": [
     1,
     23,
     1
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000
   },
   "lists_changed": 5,
   "top10_with_known_skills": {
    "before": 0.096,
    "after": 0.11200000000000002
   },
   "top10_explained_by_a_matched_skill": {
    "before": 0.07600000000000001,
    "after": 0.08800000000000001
   }
  },
  "candidates": {
   "before": 204.92,
   "after": 207.92,
   "found_by_skills_before": 8.44,
   "found_by_skills_after": 13.12
  }
 }
}
```

Per-unit rows (keys ending in `_rows`) are only in the JSON file.

## Metric definitions

- **ndcg@10**: NDCG at 10 with gain 2^grade - 1; None when the query has no relevant job
- **recall@10**: share of all jobs graded 1 or 2 that appear in the top 10
- **mrr**: 1 / rank of the first job graded 2, averaged over scorable queries
- **precision@10**: jobs graded 2 in the top 10, divided by 10
- **unjudged@10**: share of the top 10 without any label; unjudged jobs count as not relevant
- **ndcg@5**: NDCG at 5, as NDCG at 10
- **precision@5**: jobs graded 2 in the top 5, divided by 5
- **recall@5**: share of all jobs graded 1 or 2 that appear in the top 5
- **judged@10**: share of the top 10 with a grade (1 - unjudged@10)
- **ndcg_<dimension>@10**: recommendations: NDCG at 10 with that dimension's 0-2 grade (role, practical, qualified, fit; see recommendation_benchmark.py)
- **ndcg_<dimension>@10_judged_only**: the same over the judged jobs of the list only (a check on pooling bias)
- **overlap@10**: share of a list's top 10 also in the reference list's top 10
- **catalogue_coverage**: distinct jobs recommended to all candidates / jobs in the catalogue
- **repetition**: 1 - distinct jobs / list places over all candidates

## Where the labels come from

- recommendation_benchmark_profiles: no labels (inputs only). the 10 Phase 4B profiles unchanged plus 15 written by Claude on 2026-12-22
- recommendation_labels_ai_v2: AI-generated labels. recommendation_labels_ai (2026-12-20) plus judgements added blind by Claude on 2026-12-22; the earlier version is kept unchanged for the historical results
- recommendation_labels_7b_ai: AI-generated labels. blind pooled judging by Claude on 2026-12-22 (evals/judging.py): role, place, pay, level, skills

## Limitations

- recommendation_benchmark_profiles: invented, not real users
- recommendation_benchmark_profiles: written by the same assistant that judges them
- recommendation_labels_ai_v2: not reviewed by a human
- recommendation_labels_ai_v2: place and level are also weighted ranking features, which may favour the weighted ranking
- recommendation_labels_7b_ai: not reviewed by a human
- recommendation_labels_7b_ai: excerpts, not always the full description
- recommendation_labels_7b_ai: place, pay and level are also ranking features
- all judgements are by an AI assistant; place, pay and level are also ranking features, so the practical grade favours rankings that use them
- the final profiles were written and judged by the same assistant
- Phase 4B judgements have no pay or skills facts (unknown)

Latency (ms): {'vector': {'median': 107.67291599950113, 'p95': 136.65525000033085, 'calls': 75}, 'weighted': {'median': 120.81708300138416, 'p95': 156.3437500008149, 'calls': 75}, 'personalised': {'median': 138.17154199932702, 'p95': 190.64904100014246, 'calls': 186}}
