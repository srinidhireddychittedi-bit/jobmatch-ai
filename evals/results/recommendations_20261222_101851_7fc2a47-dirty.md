# recommendations: recommendations/default

2026-12-22T10:18:51+00:00, commit `7fc2a47-dirty` (uncommitted changes), corpus `ac6aa4ed1f2a-f30d444a41df`, seed 0.

Datasets: `recommendation_profiles@cfc85ccb6dfd`, `recommendation_labels_ai_v2@5e06fc4dfc72`

Counts: examples 10, scored 10, excluded 0, failed 0

## Results

```json
{
 "dataset": "3d5e481a0432",
 "vocabulary": "516a4788c756",
 "model": "BAAI/bge-small-en-v1.5",
 "weights": {
  "semantic": 0.5,
  "required_skills": 0.15,
  "preferred_skills": 0.05,
  "seniority": 0.1,
  "location": 0.12,
  "salary": 0.05,
  "freshness": 0.03
 },
 "labelled_by": "AI assistant, not checked by a person",
 "judged": 279,
 "active_jobs": 1213,
 "jobs_with_skills": 92,
 "open": {
  "vector": 0.7812561371652689,
  "original formula": 0.773507447259578,
  "original, no cap": 0.7828165711981496,
  "original, wider band": 0.7498574664975008,
  "original, no freshness": 0.7659350605770423,
  "original, no seniority": 0.7512839151432182,
  "original, no skills": 0.7900747393223387,
  "weighted": 0.7880850587152823
 },
 "biased": {
  "vector": 0.6123064071953803,
  "original formula": 0.5632688916428463
 },
 "cold": {
  "vector": {
   "ndcg_fit": 0.3323459392361352,
   "ndcg_role": 0.7812561371652689,
   "precision_fit": 0.15,
   "recall_fit": 0.6197916666666666,
   "unjudged": 0.0,
   "coverage": 0.89,
   "companies": 8.4,
   "similarity_within": 0.7471651391843371
  },
  "vector, company cap": {
   "ndcg_fit": 0.33352073449767994,
   "ndcg_role": 0.770216089478632,
   "precision_fit": 0.15,
   "recall_fit": 0.6197916666666666,
   "unjudged": 0.0,
   "coverage": 0.88,
   "companies": 8.8,
   "similarity_within": 0.7437028768376189
  },
  "original formula": {
   "ndcg_fit": 0.4830136915749844,
   "ndcg_role": 0.6409222065424977,
   "precision_fit": 0.16999999999999998,
   "recall_fit": 0.6927083333333334,
   "unjudged": 0.0,
   "coverage": 0.79,
   "companies": 9.1,
   "similarity_within": 0.7197470936168073
  },
  "original formula, no cap": {
   "ndcg_fit": 0.49269995469579164,
   "ndcg_role": 0.6642770993130076,
   "precision_fit": 0.18,
   "recall_fit": 0.7083333333333334,
   "unjudged": 0.0,
   "coverage": 0.8,
   "companies": 8.6,
   "similarity_within": 0.7264812148933031
  },
  "weighted": {
   "ndcg_fit": 0.6594821378890474,
   "ndcg_role": 0.6387884896040952,
   "precision_fit": 0.19,
   "recall_fit": 0.8489583333333334,
   "unjudged": 0.0,
   "coverage": 0.86,
   "companies": 9.0,
   "similarity_within": 0.7237309969161878
  },
  "weighted, no cap": {
   "ndcg_fit": 0.643630052470469,
   "ndcg_role": 0.6584984219736905,
   "precision_fit": 0.19,
   "recall_fit": 0.8489583333333334,
   "unjudged": 0.0,
   "coverage": 0.86,
   "companies": 8.7,
   "similarity_within": 0.7275045423990308
  },
  "weighted, no skills": {
   "ndcg_fit": 0.6151324797942543,
   "ndcg_role": 0.6552654940345111,
   "precision_fit": 0.2,
   "recall_fit": 0.8697916666666666,
   "unjudged": 0.0,
   "coverage": 0.82,
   "companies": 9.0,
   "similarity_within": 0.7260445981100797
  },
  "weighted, no seniority": {
   "ndcg_fit": 0.542936592907753,
   "ndcg_role": 0.6574204898415905,
   "precision_fit": 0.18,
   "recall_fit": 0.828125,
   "unjudged": 0.0,
   "coverage": 0.82,
   "companies": 9.0,
   "similarity_within": 0.7268588481045515
  },
  "weighted, no location": {
   "ndcg_fit": 0.37719304862817044,
   "ndcg_role": 0.7880850587152823,
   "precision_fit": 0.15,
   "recall_fit": 0.6458333333333334,
   "unjudged": 0.0,
   "coverage": 0.86,
   "companies": 8.8,
   "similarity_within": 0.7407373400134988
  },
  "weighted, no salary": {
   "ndcg_fit": 0.6515960258656831,
   "ndcg_role": 0.6432858509369608,
   "precision_fit": 0.19,
   "recall_fit": 0.8489583333333334,
   "unjudged": 0.0,
   "coverage": 0.85,
   "companies": 9.0,
   "similarity_within": 0.7254952721570158
  },
  "weighted, no freshness": {
   "ndcg_fit": 0.6666471587119055,
   "ndcg_role": 0.6469592637770435,
   "precision_fit": 0.19,
   "recall_fit": 0.8489583333333334,
   "unjudged": 0.0,
   "coverage": 0.86,
   "companies": 9.1,
   "similarity_within": 0.724093772671649
  }
 },
 "after": {
  "vector": {
   "ndcg_fit": 0.1867006943005413,
   "ndcg_role": 0.7522110391428629,
   "precision_fit": 0.06,
   "recall_fit": 0.5333333333333333,
   "unjudged": 0.0,
   "coverage": 0.85,
   "companies": 8.6,
   "similarity_within": 0.7329153867164435
  },
  "weighted": {
   "ndcg_fit": 0.4707841059926649,
   "ndcg_role": 0.5840749313161546,
   "precision_fit": 0.04,
   "recall_fit": 0.35555555555555557,
   "unjudged": 0.0,
   "coverage": 0.86,
   "companies": 9.1,
   "similarity_within": 0.7158423850029476
  },
  "personalised": {
   "ndcg_fit": 0.47899980865914593,
   "ndcg_role": 0.5669506975930608,
   "precision_fit": 0.06000000000000001,
   "recall_fit": 0.6888888888888888,
   "unjudged": 0.0,
   "coverage": 0.86,
   "companies": 9.3,
   "similarity_within": 0.7214176327885071
  }
 },
 "differences": [
  {
   "when": "cold",
   "a": "vector, company cap",
   "b": "vector",
   "ndcg_fit": [
    0.0011747952615446921,
    -0.005726246078144648,
    0.008011733657730247
   ],
   "ndcg_role": [
    -0.011040047686636922,
    -0.03337667624855101,
    0.00848277175986023
   ]
  },
  {
   "when": "cold",
   "a": "original formula",
   "b": "vector",
   "ndcg_fit": [
    0.15066775233884924,
    0.04772782365516428,
    0.269534252112191
   ],
   "ndcg_role": [
    -0.14033393062277127,
    -0.2145253582073865,
    -0.06339850769207056
   ]
  },
  {
   "when": "cold",
   "a": "original formula, no cap",
   "b": "vector",
   "ndcg_fit": [
    0.16035401545965647,
    0.05729093845961848,
    0.27694384805839234
   ],
   "ndcg_role": [
    -0.11697903785226134,
    -0.19103763357753567,
    -0.04177408307802734
   ]
  },
  {
   "when": "cold",
   "a": "weighted",
   "b": "vector",
   "ndcg_fit": [
    0.3271361986529122,
    0.1855976821168487,
    0.4596430291667895
   ],
   "ndcg_role": [
    -0.1424676475611737,
    -0.18469393570211234,
    -0.09542974468764545
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no cap",
   "b": "vector",
   "ndcg_fit": [
    0.31128411323433386,
    0.17751345572996827,
    0.4354194876934353
   ],
   "ndcg_role": [
    -0.12275771519157838,
    -0.16326027874220678,
    -0.07982488085323149
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no skills",
   "b": "vector",
   "ndcg_fit": [
    0.2827865405581191,
    0.15412787794561106,
    0.41119285063772815
   ],
   "ndcg_role": [
    -0.12599064313075786,
    -0.1752207477344234,
    -0.06639285494500327
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no seniority",
   "b": "vector",
   "ndcg_fit": [
    0.21059065367161786,
    0.07743255460420571,
    0.345799432621924
   ],
   "ndcg_role": [
    -0.12383564732367838,
    -0.1575204057815584,
    -0.08904325438514357
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no location",
   "b": "vector",
   "ndcg_fit": [
    0.04484710939203525,
    -0.01914453044540969,
    0.12495207743591845
   ],
   "ndcg_role": [
    0.006828921550013389,
    -0.052468005813584816,
    0.07387068042966163
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no salary",
   "b": "vector",
   "ndcg_fit": [
    0.31925008662954785,
    0.18236132778608818,
    0.44629984569612435
   ],
   "ndcg_role": [
    -0.13797028622830804,
    -0.18230476150556035,
    -0.09084752903140578
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no freshness",
   "b": "vector",
   "ndcg_fit": [
    0.3343012194757703,
    0.1970782092356612,
    0.46370815532924653
   ],
   "ndcg_role": [
    -0.13429687338822532,
    -0.17869482939736864,
    -0.08698770380493245
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no cap",
   "b": "weighted",
   "ndcg_fit": [
    -0.01585208541857839,
    -0.043528220315686005,
    0.0
   ],
   "ndcg_role": [
    0.019709932369595295,
    0.0,
    0.039549041614533945
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no skills",
   "b": "weighted",
   "ndcg_fit": [
    -0.04434965809479317,
    -0.12263557705830497,
    0.020039785803503296
   ],
   "ndcg_role": [
    0.016477004430415824,
    -0.011740397757478727,
    0.05069867018858398
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no seniority",
   "b": "weighted",
   "ndcg_fit": [
    -0.1165455449812944,
    -0.2253763431450448,
    -0.03322846116382733
   ],
   "ndcg_role": [
    0.01863200023749531,
    -0.02058851348279118,
    0.055533270505460974
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no location",
   "b": "weighted",
   "ndcg_fit": [
    -0.28228908926087704,
    -0.3864287914884514,
    -0.1713320998811641
   ],
   "ndcg_role": [
    0.14929656911118708,
    0.09631284249406462,
    0.2062742601286856
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no salary",
   "b": "weighted",
   "ndcg_fit": [
    -0.007886112023364412,
    -0.023658336070093232,
    0.0
   ],
   "ndcg_role": [
    0.004497361332865634,
    -0.005857495986632333,
    0.019349579985229237
   ]
  },
  {
   "when": "cold",
   "a": "weighted, no freshness",
   "b": "weighted",
   "ndcg_fit": [
    0.0071650208228580484,
    0.0,
    0.018315274895926204
   ],
   "ndcg_role": [
    0.008170774172948347,
    -0.0003666768822329747,
    0.02302800200492928
   ]
  },
  {
   "when": "after",
   "a": "personalised",
   "b": "weighted",
   "ndcg_fit": [
    0.008215702666481008,
    -0.08749539601471651,
    0.10438474796926638
   ],
   "ndcg_role": [
    -0.017124233723093768,
    -0.08033806226889564,
    0.040402118413848866
   ]
  },
  {
   "when": "after",
   "a": "personalised",
   "b": "vector",
   "ndcg_fit": [
    0.2922991143586046,
    0.19195007059348462,
    0.4000583335588498
   ],
   "ndcg_role": [
    -0.18526034154980203,
    -0.28001698771404704,
    -0.09119268246623857
   ]
  },
  {
   "when": "after",
   "a": "weighted",
   "b": "vector",
   "ndcg_fit": [
    0.2840834116921236,
    0.16760355749656422,
    0.39064581458275316
   ],
   "ndcg_role": [
    -0.1681361078267083,
    -0.23001460603120014,
    -0.10600471324115486
   ]
  },
  {
   "when": "biased",
   "a": "original formula",
   "b": "vector",
   "ndcg_fit": [
    -0.02677563691105437,
    -0.05470590526729976,
    -0.003263394213147009
   ],
   "ndcg_role": [
    -0.04903751555253396,
    -0.09679832073982866,
    -0.00033265751550049514
   ]
  },
  {
   "when": "open",
   "a": "original formula",
   "b": "vector",
   "ndcg_fit": [
    0.04951877410624765,
    -0.01941912488763029,
    0.13010432971784708
   ],
   "ndcg_role": [
    -0.007748689905690975,
    -0.07735009712158962,
    0.06650235742983972
   ]
  },
  {
   "when": "open",
   "a": "original, no cap",
   "b": "vector",
   "ndcg_fit": [
    0.048744348397286134,
    -0.017145742152699085,
    0.12778554656627034
   ],
   "ndcg_role": [
    0.0015604340328807197,
    -0.07513465753704027,
    0.0756598036635647
   ]
  },
  {
   "when": "open",
   "a": "original, wider band",
   "b": "vector",
   "ndcg_fit": [
    0.025634712529852437,
    -0.04842481096501179,
    0.12004906069338953
   ],
   "ndcg_role": [
    -0.031398670667768094,
    -0.1065881877987513,
    0.045163471455102674
   ]
  },
  {
   "when": "open",
   "a": "original, no freshness",
   "b": "vector",
   "ndcg_fit": [
    0.049863993805407944,
    -0.01584103229157707,
    0.13037749654281225
   ],
   "ndcg_role": [
    -0.015321076588226595,
    -0.08025161796431345,
    0.05884038920860015
   ]
  },
  {
   "when": "open",
   "a": "original, no seniority",
   "b": "vector",
   "ndcg_fit": [
    0.02694911936498884,
    -0.035656305479449424,
    0.10460324941221377
   ],
   "ndcg_role": [
    -0.029972222022050597,
    -0.0654621605487878,
    0.007070672334987005
   ]
  },
  {
   "when": "open",
   "a": "original, no skills",
   "b": "vector",
   "ndcg_fit": [
    0.022060635432041197,
    -0.03173501192511135,
    0.0821403653060036
   ],
   "ndcg_role": [
    0.008818602157069866,
    -0.049428955402753084,
    0.07836242620881569
   ]
  },
  {
   "when": "open",
   "a": "weighted",
   "b": "vector",
   "ndcg_fit": [
    0.03338617606053448,
    -0.022036125269190195,
    0.11088079827535482
   ],
   "ndcg_role": [
    0.006828921550013389,
    -0.052468005813584816,
    0.07387068042966163
   ]
  },
  {
   "when": "open",
   "a": "original, no cap",
   "b": "original formula",
   "ndcg_fit": [
    -0.0007744257089615126,
    -0.00703080959251704,
    0.006126615630727805
   ],
   "ndcg_role": [
    0.009309123938571695,
    -0.00978185627991468,
    0.02843303069162887
   ]
  },
  {
   "when": "open",
   "a": "original, wider band",
   "b": "original formula",
   "ndcg_fit": [
    -0.02388406157639521,
    -0.05153753299121827,
    0.0011986134276970929
   ],
   "ndcg_role": [
    -0.02364998076207712,
    -0.05580386594380713,
    -0.0007055976560410126
   ]
  },
  {
   "when": "open",
   "a": "original, no freshness",
   "b": "original formula",
   "ndcg_fit": [
    0.0003452196991602898,
    -0.031187413300946255,
    0.0263975058028821
   ],
   "ndcg_role": [
    -0.00757238668253562,
    -0.025853563425773475,
    0.007815066841557073
   ]
  },
  {
   "when": "open",
   "a": "original, no seniority",
   "b": "original formula",
   "ndcg_fit": [
    -0.02256965474125881,
    -0.055251845129976954,
    0.007862432720987269
   ],
   "ndcg_role": [
    -0.022223532116359624,
    -0.0801518968117183,
    0.028467550640248872
   ]
  },
  {
   "when": "open",
   "a": "original, no skills",
   "b": "original formula",
   "ndcg_fit": [
    -0.02745813867420645,
    -0.13299597119128476,
    0.038336888656191115
   ],
   "ndcg_role": [
    0.016567292062760842,
    -0.021716779947510333,
    0.052681537837551515
   ]
  }
 ],
 "latency_ms": {
  "vector": {
   "median": 107.79154150077375,
   "p95": 139.91129099849786
  },
  "weighted": {
   "median": 125.58345849993202,
   "p95": 163.1061669995688
  },
  "personalised": {
   "median": 157.77074999914475,
   "p95": 203.37466599994514
  }
 },
 "clipped": {
  "profile_original": 0.026666666666666665,
  "profile_now": 0.0,
  "saved_original": 0.8375,
  "saved_now": 0.0125
 },
 "masking": {
  "jobs": 280,
  "better": 76,
  "worse": 159,
  "same": 45,
  "rows": [
   {
    "profile": "backend",
    "job_id": 366,
    "share": 0.3333333333333333,
    "rank": 10,
    "rank_if_unknown": 14
   },
   {
    "profile": "backend",
    "job_id": 557,
    "share": 0.1111111111111111,
    "rank": 17,
    "rank_if_unknown": 12
   },
   {
    "profile": "backend",
    "job_id": 483,
    "share": 0.42857142857142855,
    "rank": 29,
    "rank_if_unknown": 45
   },
   {
    "profile": "backend",
    "job_id": 214,
    "share": 0.3333333333333333,
    "rank": 47,
    "rank_if_unknown": 61
   },
   {
    "profile": "backend",
    "job_id": 452,
    "share": 0.25,
    "rank": 50,
    "rank_if_unknown": 56
   },
   {
    "profile": "backend",
    "job_id": 893,
    "share": 1.0,
    "rank": 70,
    "rank_if_unknown": 201
   },
   {
    "profile": "backend",
    "job_id": 387,
    "share": 0.2222222222222222,
    "rank": 76,
    "rank_if_unknown": 81
   },
   {
    "profile": "backend",
    "job_id": 457,
    "share": 0.0,
    "rank": 92,
    "rank_if_unknown": 62
   },
   {
    "profile": "backend",
    "job_id": 18,
    "share": 0.16666666666666666,
    "rank": 99,
    "rank_if_unknown": 94
   },
   {
    "profile": "backend",
    "job_id": 989,
    "share": 0.0,
    "rank": 101,
    "rank_if_unknown": 84
   },
   {
    "profile": "backend",
    "job_id": 16,
    "share": 0.0,
    "rank": 107,
    "rank_if_unknown": 82
   },
   {
    "profile": "backend",
    "job_id": 177,
    "share": 0.1,
    "rank": 121,
    "rank_if_unknown": 107
   },
   {
    "profile": "backend",
    "job_id": 827,
    "share": 0.23076923076923078,
    "rank": 141,
    "rank_if_unknown": 151
   },
   {
    "profile": "backend",
    "job_id": 161,
    "share": 0.125,
    "rank": 143,
    "rank_if_unknown": 127
   },
   {
    "profile": "backend",
    "job_id": 19,
    "share": 0.09090909090909091,
    "rank": 165,
    "rank_if_unknown": 140
   },
   {
    "profile": "backend",
    "job_id": 159,
    "share": 1.0,
    "rank": 169,
    "rank_if_unknown": 216
   },
   {
    "profile": "backend",
    "job_id": 698,
    "share": 0.42857142857142855,
    "rank": 173,
    "rank_if_unknown": 201
   },
   {
    "profile": "backend",
    "job_id": 121,
    "share": 0.0,
    "rank": 175,
    "rank_if_unknown": 129
   },
   {
    "profile": "backend",
    "job_id": 180,
    "share": 0.0,
    "rank": 180,
    "rank_if_unknown": 141
   },
   {
    "profile": "backend",
    "job_id": 786,
    "share": 0.2857142857142857,
    "rank": 191,
    "rank_if_unknown": 200
   },
   {
    "profile": "backend",
    "job_id": 1066,
    "share": 0.16666666666666666,
    "rank": 192,
    "rank_if_unknown": 190
   },
   {
    "profile": "backend",
    "job_id": 1107,
    "share": 0.375,
    "rank": 194,
    "rank_if_unknown": 206
   },
   {
    "profile": "backend",
    "job_id": 489,
    "share": 0.2222222222222222,
    "rank": 204,
    "rank_if_unknown": 205
   },
   {
    "profile": "backend",
    "job_id": 861,
    "share": 0.0,
    "rank": 206,
    "rank_if_unknown": 191
   },
   {
    "profile": "backend",
    "job_id": 347,
    "share": 0.5,
    "rank": 207,
    "rank_if_unknown": 216
   },
   {
    "profile": "backend",
    "job_id": 976,
    "share": 0.3333333333333333,
    "rank": 208,
    "rank_if_unknown": 211
   },
   {
    "profile": "backend",
    "job_id": 124,
    "share": 0.2,
    "rank": 209,
    "rank_if_unknown": 209
   },
   {
    "profile": "backend",
    "job_id": 930,
    "share": 0.2,
    "rank": 212,
    "rank_if_unknown": 212
   },
   {
    "profile": "backend",
    "job_id": 439,
    "share": 0.4,
    "rank": 213,
    "rank_if_unknown": 217
   },
   {
    "profile": "backend",
    "job_id": 97,
    "share": 0.3333333333333333,
    "rank": 214,
    "rank_if_unknown": 216
   },
   {
    "profile": "backend",
    "job_id": 412,
    "share": 0.0,
    "rank": 215,
    "rank_if_unknown": 212
   },
   {
    "profile": "backend",
    "job_id": 443,
    "share": 0.1,
    "rank": 216,
    "rank_if_unknown": 213
   },
   {
    "profile": "backend",
    "job_id": 160,
    "share": 0.0,
    "rank": 217,
    "rank_if_unknown": 216
   },
   {
    "profile": "backend",
    "job_id": 772,
    "share": 0.25,
    "rank": 218,
    "rank_if_unknown": 219
   },
   {
    "profile": "backend",
    "job_id": 581,
    "share": 0.2,
    "rank": 219,
    "rank_if_unknown": 219
   },
   {
    "profile": "backend",
    "job_id": 891,
    "share": 0.5,
    "rank": 220,
    "rank_if_unknown": 221
   },
   {
    "profile": "backend",
    "job_id": 1,
    "share": 0.0,
    "rank": 221,
    "rank_if_unknown": 221
   },
   {
    "profile": "backend",
    "job_id": 935,
    "share": 0.25,
    "rank": 222,
    "rank_if_unknown": 222
   },
   {
    "profile": "backend",
    "job_id": 462,
    "share": 0.2,
    "rank": 223,
    "rank_if_unknown": 223
   },
   {
    "profile": "backend",
    "job_id": 773,
    "share": 0.0,
    "rank": 224,
    "rank_if_unknown": 224
   },
   {
    "profile": "data_ml",
    "job_id": 557,
    "share": 0.1111111111111111,
    "rank": 3,
    "rank_if_unknown": 3
   },
   {
    "profile": "data_ml",
    "job_id": 366,
    "share": 0.3333333333333333,
    "rank": 9,
    "rank_if_unknown": 11
   },
   {
    "profile": "data_ml",
    "job_id": 698,
    "share": 0.42857142857142855,
    "rank": 17,
    "rank_if_unknown": 26
   },
   {
    "profile": "data_ml",
    "job_id": 124,
    "share": 0.6,
    "rank": 26,
    "rank_if_unknown": 58
   },
   {
    "profile": "data_ml",
    "job_id": 893,
    "share": 1.0,
    "rank": 41,
    "rank_if_unknown": 155
   },
   {
    "profile": "data_ml",
    "job_id": 16,
    "share": 0.0,
    "rank": 49,
    "rank_if_unknown": 38
   },
   {
    "profile": "data_ml",
    "job_id": 1012,
    "share": 0.5,
    "rank": 65,
    "rank_if_unknown": 117
   },
   {
    "profile": "data_ml",
    "job_id": 159,
    "share": 1.0,
    "rank": 82,
    "rank_if_unknown": 202
   },
   {
    "profile": "data_ml",
    "job_id": 161,
    "share": 0.125,
    "rank": 85,
    "rank_if_unknown": 69
   },
   {
    "profile": "data_ml",
    "job_id": 935,
    "share": 0.5,
    "rank": 101,
    "rank_if_unknown": 147
   },
   {
    "profile": "data_ml",
    "job_id": 827,
    "share": 0.15384615384615385,
    "rank": 132,
    "rank_if_unknown": 127
   },
   {
    "profile": "data_ml",
    "job_id": 387,
    "share": 0.1111111111111111,
    "rank": 136,
    "rank_if_unknown": 126
   },
   {
    "profile": "data_ml",
    "job_id": 439,
    "share": 0.4,
    "rank": 152,
    "rank_if_unknown": 185
   },
   {
    "profile": "data_ml",
    "job_id": 452,
    "share": 0.0,
    "rank": 165,
    "rank_if_unknown": 130
   },
   {
    "profile": "data_ml",
    "job_id": 483,
    "share": 0.2857142857142857,
    "rank": 181,
    "rank_if_unknown": 191
   },
   {
    "profile": "data_ml",
    "job_id": 177,
    "share": 0.0,
    "rank": 191,
    "rank_if_unknown": 160
   },
   {
    "profile": "data_ml",
    "job_id": 121,
    "share": 0.0,
    "rank": 192,
    "rank_if_unknown": 158
   },
   {
    "profile": "data_ml",
    "job_id": 412,
    "share": 0.0,
    "rank": 194,
    "rank_if_unknown": 179
   },
   {
    "profile": "data_ml",
    "job_id": 786,
    "share": 0.21428571428571427,
    "rank": 197,
    "rank_if_unknown": 197
   },
   {
    "profile": "data_ml",
    "job_id": 1107,
    "share": 0.125,
    "rank": 199,
    "rank_if_unknown": 195
   },
   {
    "profile": "data_ml",
    "job_id": 457,
    "share": 0.0,
    "rank": 200,
    "rank_if_unknown": 178
   },
   {
    "profile": "data_ml",
    "job_id": 214,
    "share": 0.0,
    "rank": 202,
    "rank_if_unknown": 182
   },
   {
    "profile": "data_ml",
    "job_id": 581,
    "share": 0.2,
    "rank": 204,
    "rank_if_unknown": 204
   },
   {
    "profile": "data_ml",
    "job_id": 976,
    "share": 0.16666666666666666,
    "rank": 209,
    "rank_if_unknown": 207
   },
   {
    "profile": "data_ml",
    "job_id": 891,
    "share": 0.5,
    "rank": 211,
    "rank_if_unknown": 214
   },
   {
    "profile": "data_ml",
    "job_id": 989,
    "share": 0.0,
    "rank": 212,
    "rank_if_unknown": 210
   },
   {
    "profile": "data_ml",
    "job_id": 160,
    "share": 0.0,
    "rank": 213,
    "rank_if_unknown": 212
   },
   {
    "profile": "data_ml",
    "job_id": 97,
    "share": 0.3333333333333333,
    "rank": 214,
    "rank_if_unknown": 216
   },
   {
    "profile": "data_ml",
    "job_id": 489,
    "share": 0.1111111111111111,
    "rank": 215,
    "rank_if_unknown": 214
   },
   {
    "profile": "data_ml",
    "job_id": 773,
    "share": 0.3333333333333333,
    "rank": 216,
    "rank_if_unknown": 217
   },
   {
    "profile": "data_ml",
    "job_id": 772,
    "share": 0.1875,
    "rank": 217,
    "rank_if_unknown": 217
   },
   {
    "profile": "data_ml",
    "job_id": 462,
    "share": 0.2,
    "rank": 218,
    "rank_if_unknown": 218
   },
   {
    "profile": "data_ml",
    "job_id": 1,
    "share": 0.0,
    "rank": 219,
    "rank_if_unknown": 219
   },
   {
    "profile": "devops",
    "job_id": 483,
    "share": 0.7142857142857143,
    "rank": 11,
    "rank_if_unknown": 42
   },
   {
    "profile": "devops",
    "job_id": 214,
    "share": 0.3333333333333333,
    "rank": 14,
    "rank_if_unknown": 22
   },
   {
    "profile": "devops",
    "job_id": 1066,
    "share": 0.16666666666666666,
    "rank": 27,
    "rank_if_unknown": 26
   },
   {
    "profile": "devops",
    "job_id": 827,
    "share": 0.46153846153846156,
    "rank": 39,
    "rank_if_unknown": 62
   },
   {
    "profile": "devops",
    "job_id": 1107,
    "share": 0.5,
    "rank": 48,
    "rank_if_unknown": 77
   },
   {
    "profile": "devops",
    "job_id": 976,
    "share": 0.16666666666666666,
    "rank": 62,
    "rank_if_unknown": 62
   },
   {
    "profile": "devops",
    "job_id": 557,
    "share": 0.2222222222222222,
    "rank": 69,
    "rank_if_unknown": 69
   },
   {
    "profile": "devops",
    "job_id": 161,
    "share": 0.375,
    "rank": 72,
    "rank_if_unknown": 93
   },
   {
    "profile": "devops",
    "job_id": 18,
    "share": 0.3333333333333333,
    "rank": 84,
    "rank_if_unknown": 103
   },
   {
    "profile": "devops",
    "job_id": 16,
    "share": 0.0,
    "rank": 88,
    "rank_if_unknown": 92
   },
   {
    "profile": "devops",
    "job_id": 989,
    "share": 0.0,
    "rank": 103,
    "rank_if_unknown": 101
   },
   {
    "profile": "devops",
    "job_id": 387,
    "share": 0.2222222222222222,
    "rank": 104,
    "rank_if_unknown": 107
   },
   {
    "profile": "devops",
    "job_id": 412,
    "share": 0.0,
    "rank": 110,
    "rank_if_unknown": 102
   },
   {
    "profile": "devops",
    "job_id": 159,
    "share": 1.0,
    "rank": 118,
    "rank_if_unknown": 213
   },
   {
    "profile": "devops",
    "job_id": 280,
    "share": 0.0,
    "rank": 138,
    "rank_if_unknown": 103
   },
   {
    "profile": "devops",
    "job_id": 452,
    "share": 0.0,
    "rank": 139,
    "rank_if_unknown": 103
   },
   {
    "profile": "devops",
    "job_id": 366,
    "share": 0.3333333333333333,
    "rank": 146,
    "rank_if_unknown": 167
   },
   {
    "profile": "devops",
    "job_id": 893,
    "share": 1.0,
    "rank": 151,
    "rank_if_unknown": 214
   },
   {
    "profile": "devops",
    "job_id": 698,
    "share": 0.42857142857142855,
    "rank": 155,
    "rank_if_unknown": 193
   },
   {
    "profile": "devops",
    "job_id": 457,
    "share": 0.0,
    "rank": 182,
    "rank_if_unknown": 146
   },
   {
    "profile": "devops",
    "job_id": 19,
    "share": 0.09090909090909091,
    "rank": 183,
    "rank_if_unknown": 167
   },
   {
    "profile": "devops",
    "job_id": 1157,
    "share": 0.0,
    "rank": 186,
    "rank_if_unknown": 153
   },
   {
    "profile": "devops",
    "job_id": 447,
    "share": 0.5,
    "rank": 196,
    "rank_if_unknown": 210
   },
   {
    "profile": "devops",
    "job_id": 861,
    "share": 0.0,
    "rank": 207,
    "rank_if_unknown": 181
   },
   {
    "profile": "devops",
    "job_id": 581,
    "share": 0.4,
    "rank": 208,
    "rank_if_unknown": 212
   },
   {
    "profile": "devops",
    "job_id": 443,
    "share": 0.2,
    "rank": 209,
    "rank_if_unknown": 209
   },
   {
    "profile": "devops",
    "job_id": 150,
    "share": 0.0,
    "rank": 210,
    "rank_if_unknown": 204
   },
   {
    "profile": "devops",
    "job_id": 786,
    "share": 0.2857142857142857,
    "rank": 211,
    "rank_if_unknown": 212
   },
   {
    "profile": "devops",
    "job_id": 935,
    "share": 0.25,
    "rank": 213,
    "rank_if_unknown": 213
   },
   {
    "profile": "devops",
    "job_id": 489,
    "share": 0.1111111111111111,
    "rank": 214,
    "rank_if_unknown": 213
   },
   {
    "profile": "devops",
    "job_id": 930,
    "share": 0.2,
    "rank": 215,
    "rank_if_unknown": 215
   },
   {
    "profile": "devops",
    "job_id": 160,
    "share": 0.0,
    "rank": 216,
    "rank_if_unknown": 214
   },
   {
    "profile": "devops",
    "job_id": 124,
    "share": 0.2,
    "rank": 217,
    "rank_if_unknown": 217
   },
   {
    "profile": "devops",
    "job_id": 439,
    "share": 0.2,
    "rank": 218,
    "rank_if_unknown": 218
   },
   {
    "profile": "devops",
    "job_id": 772,
    "share": 0.25,
    "rank": 219,
    "rank_if_unknown": 219
   },
   {
    "profile": "devops",
    "job_id": 97,
    "share": 0.16666666666666666,
    "rank": 220,
    "rank_if_unknown": 220
   },
   {
    "profile": "devops",
    "job_id": 891,
    "share": 0.25,
    "rank": 221,
    "rank_if_unknown": 221
   },
   {
    "profile": "devops",
    "job_id": 773,
    "share": 0.0,
    "rank": 222,
    "rank_if_unknown": 222
   },
   {
    "profile": "frontend",
    "job_id": 989,
    "share": 0.5,
    "rank": 2,
    "rank_if_unknown": 4
   },
   {
    "profile": "frontend",
    "job_id": 452,
    "share": 0.75,
    "rank": 3,
    "rank_if_unknown": 9
   },
   {
    "profile": "frontend",
    "job_id": 387,
    "share": 0.3333333333333333,
    "rank": 15,
    "rank_if_unknown": 19
   },
   {
    "profile": "frontend",
    "job_id": 443,
    "share": 0.1,
    "rank": 24,
    "rank_if_unknown": 19
   },
   {
    "profile": "frontend",
    "job_id": 457,
    "share": 0.0,
    "rank": 27,
    "rank_if_unknown": 22
   },
   {
    "profile": "frontend",
    "job_id": 483,
    "share": 0.2857142857142857,
    "rank": 42,
    "rank_if_unknown": 53
   },
   {
    "profile": "frontend",
    "job_id": 698,
    "share": 0.2857142857142857,
    "rank": 84,
    "rank_if_unknown": 92
   },
   {
    "profile": "frontend",
    "job_id": 849,
    "share": 0.0,
    "rank": 108,
    "rank_if_unknown": 73
   },
   {
    "profile": "frontend",
    "job_id": 180,
    "share": 0.0,
    "rank": 113,
    "rank_if_unknown": 76
   },
   {
    "profile": "frontend",
    "job_id": 827,
    "share": 0.0,
    "rank": 123,
    "rank_if_unknown": 88
   },
   {
    "profile": "frontend",
    "job_id": 214,
    "share": 0.0,
    "rank": 167,
    "rank_if_unknown": 127
   },
   {
    "profile": "frontend",
    "job_id": 581,
    "share": 0.2,
    "rank": 169,
    "rank_if_unknown": 169
   },
   {
    "profile": "frontend",
    "job_id": 177,
    "share": 0.0,
    "rank": 180,
    "rank_if_unknown": 135
   },
   {
    "profile": "frontend",
    "job_id": 366,
    "share": 0.0,
    "rank": 194,
    "rank_if_unknown": 139
   },
   {
    "profile": "frontend",
    "job_id": 347,
    "share": 0.0,
    "rank": 201,
    "rank_if_unknown": 194
   },
   {
    "profile": "frontend",
    "job_id": 786,
    "share": 0.07142857142857142,
    "rank": 202,
    "rank_if_unknown": 201
   },
   {
    "profile": "frontend",
    "job_id": 489,
    "share": 0.1111111111111111,
    "rank": 203,
    "rank_if_unknown": 202
   },
   {
    "profile": "frontend",
    "job_id": 462,
    "share": 0.6,
    "rank": 204,
    "rank_if_unknown": 209
   },
   {
    "profile": "frontend",
    "job_id": 861,
    "share": 0.0,
    "rank": 205,
    "rank_if_unknown": 202
   },
   {
    "profile": "frontend",
    "job_id": 1107,
    "share": 0.125,
    "rank": 206,
    "rank_if_unknown": 204
   },
   {
    "profile": "frontend",
    "job_id": 930,
    "share": 0.2,
    "rank": 207,
    "rank_if_unknown": 207
   },
   {
    "profile": "frontend",
    "job_id": 976,
    "share": 0.08333333333333333,
    "rank": 208,
    "rank_if_unknown": 207
   },
   {
    "profile": "frontend",
    "job_id": 772,
    "share": 0.0625,
    "rank": 209,
    "rank_if_unknown": 209
   },
   {
    "profile": "product",
    "job_id": 1056,
    "share": 1.0,
    "rank": 1,
    "rank_if_unknown": 5
   },
   {
    "profile": "product",
    "job_id": 185,
    "share": 0.0,
    "rank": 21,
    "rank_if_unknown": 10
   },
   {
    "profile": "product",
    "job_id": 948,
    "share": 0.2,
    "rank": 28,
    "rank_if_unknown": 28
   },
   {
    "profile": "product",
    "job_id": 18,
    "share": 0.16666666666666666,
    "rank": 48,
    "rank_if_unknown": 45
   },
   {
    "profile": "product",
    "job_id": 1157,
    "share": 0.0,
    "rank": 69,
    "rank_if_unknown": 48
   },
   {
    "profile": "product",
    "job_id": 905,
    "share": 0.0,
    "rank": 79,
    "rank_if_unknown": 56
   },
   {
    "profile": "product",
    "job_id": 861,
    "share": 0.0,
    "rank": 88,
    "rank_if_unknown": 60
   },
   {
    "profile": "product",
    "job_id": 609,
    "share": 0.0,
    "rank": 92,
    "rank_if_unknown": 62
   },
   {
    "profile": "product",
    "job_id": 30,
    "share": 0.0,
    "rank": 93,
    "rank_if_unknown": 64
   },
   {
    "profile": "product",
    "job_id": 930,
    "share": 0.0,
    "rank": 94,
    "rank_if_unknown": 69
   },
   {
    "profile": "product",
    "job_id": 452,
    "share": 0.0,
    "rank": 127,
    "rank_if_unknown": 95
   },
   {
    "profile": "product",
    "job_id": 121,
    "share": 0.0,
    "rank": 160,
    "rank_if_unknown": 118
   },
   {
    "profile": "product",
    "job_id": 366,
    "share": 0.0,
    "rank": 176,
    "rank_if_unknown": 142
   },
   {
    "profile": "product",
    "job_id": 976,
    "share": 0.08333333333333333,
    "rank": 181,
    "rank_if_unknown": 167
   },
   {
    "profile": "product",
    "job_id": 160,
    "share": 0.5,
    "rank": 198,
    "rank_if_unknown": 204
   },
   {
    "profile": "product",
    "job_id": 698,
    "share": 0.14285714285714285,
    "rank": 199,
    "rank_if_unknown": 197
   },
   {
    "profile": "product",
    "job_id": 14,
    "share": 0.0,
    "rank": 200,
    "rank_if_unknown": 173
   },
   {
    "profile": "product",
    "job_id": 462,
    "share": 0.2,
    "rank": 201,
    "rank_if_unknown": 201
   },
   {
    "profile": "product",
    "job_id": 347,
    "share": 0.0,
    "rank": 202,
    "rank_if_unknown": 181
   },
   {
    "profile": "product",
    "job_id": 891,
    "share": 0.25,
    "rank": 203,
    "rank_if_unknown": 204
   },
   {
    "profile": "product",
    "job_id": 13,
    "share": 0.0,
    "rank": 204,
    "rank_if_unknown": 201
   },
   {
    "profile": "product",
    "job_id": 439,
    "share": 0.2,
    "rank": 205,
    "rank_if_unknown": 205
   },
   {
    "profile": "product",
    "job_id": 97,
    "share": 0.16666666666666666,
    "rank": 206,
    "rank_if_unknown": 206
   },
   {
    "profile": "product",
    "job_id": 786,
    "share": 0.07142857142857142,
    "rank": 207,
    "rank_if_unknown": 206
   },
   {
    "profile": "product",
    "job_id": 1,
    "share": 0.0,
    "rank": 208,
    "rank_if_unknown": 208
   },
   {
    "profile": "product",
    "job_id": 772,
    "share": 0.0625,
    "rank": 209,
    "rank_if_unknown": 208
   },
   {
    "profile": "product",
    "job_id": 773,
    "share": 0.0,
    "rank": 210,
    "rank_if_unknown": 210
   },
   {
    "profile": "customer_success",
    "job_id": 1091,
    "share": 0.0,
    "rank": 19,
    "rank_if_unknown": 15
   },
   {
    "profile": "customer_success",
    "job_id": 990,
    "share": 1.0,
    "rank": 41,
    "rank_if_unknown": 131
   },
   {
    "profile": "customer_success",
    "job_id": 948,
    "share": 0.0,
    "rank": 49,
    "rank_if_unknown": 33
   },
   {
    "profile": "customer_success",
    "job_id": 1109,
    "share": 0.0,
    "rank": 50,
    "rank_if_unknown": 34
   },
   {
    "profile": "customer_success",
    "job_id": 150,
    "share": 1.0,
    "rank": 58,
    "rank_if_unknown": 153
   },
   {
    "profile": "customer_success",
    "job_id": 5,
    "share": 0.0,
    "rank": 59,
    "rank_if_unknown": 39
   },
   {
    "profile": "customer_success",
    "job_id": 976,
    "share": 0.08333333333333333,
    "rank": 65,
    "rank_if_unknown": 48
   },
   {
    "profile": "customer_success",
    "job_id": 121,
    "share": 0.0,
    "rank": 69,
    "rank_if_unknown": 51
   },
   {
    "profile": "customer_success",
    "job_id": 991,
    "share": 0.0,
    "rank": 70,
    "rank_if_unknown": 52
   },
   {
    "profile": "customer_success",
    "job_id": 452,
    "share": 0.0,
    "rank": 82,
    "rank_if_unknown": 69
   },
   {
    "profile": "customer_success",
    "job_id": 30,
    "share": 0.0,
    "rank": 89,
    "rank_if_unknown": 73
   },
   {
    "profile": "customer_success",
    "job_id": 609,
    "share": 0.0,
    "rank": 118,
    "rank_if_unknown": 88
   },
   {
    "profile": "customer_success",
    "job_id": 930,
    "share": 0.0,
    "rank": 127,
    "rank_if_unknown": 98
   },
   {
    "profile": "customer_success",
    "job_id": 185,
    "share": 0.0,
    "rank": 142,
    "rank_if_unknown": 104
   },
   {
    "profile": "customer_success",
    "job_id": 905,
    "share": 0.0,
    "rank": 153,
    "rank_if_unknown": 117
   },
   {
    "profile": "customer_success",
    "job_id": 462,
    "share": 0.0,
    "rank": 176,
    "rank_if_unknown": 132
   },
   {
    "profile": "customer_success",
    "job_id": 1056,
    "share": 0.0,
    "rank": 178,
    "rank_if_unknown": 139
   },
   {
    "profile": "customer_success",
    "job_id": 366,
    "share": 0.0,
    "rank": 192,
    "rank_if_unknown": 184
   },
   {
    "profile": "customer_success",
    "job_id": 97,
    "share": 0.16666666666666666,
    "rank": 201,
    "rank_if_unknown": 201
   },
   {
    "profile": "customer_success",
    "job_id": 861,
    "share": 0.0,
    "rank": 202,
    "rank_if_unknown": 199
   },
   {
    "profile": "designer",
    "job_id": 185,
    "share": 0.0,
    "rank": 10,
    "rank_if_unknown": 5
   },
   {
    "profile": "designer",
    "job_id": 786,
    "share": 0.0,
    "rank": 17,
    "rank_if_unknown": 8
   },
   {
    "profile": "designer",
    "job_id": 180,
    "share": 0.0,
    "rank": 29,
    "rank_if_unknown": 21
   },
   {
    "profile": "designer",
    "job_id": 177,
    "share": 0.0,
    "rank": 30,
    "rank_if_unknown": 22
   },
   {
    "profile": "designer",
    "job_id": 443,
    "share": 0.0,
    "rank": 38,
    "rank_if_unknown": 23
   },
   {
    "profile": "designer",
    "job_id": 1056,
    "share": 0.0,
    "rank": 39,
    "rank_if_unknown": 24
   },
   {
    "profile": "designer",
    "job_id": 772,
    "share": 0.0,
    "rank": 66,
    "rank_if_unknown": 39
   },
   {
    "profile": "designer",
    "job_id": 989,
    "share": 0.0,
    "rank": 83,
    "rank_if_unknown": 57
   },
   {
    "profile": "designer",
    "job_id": 930,
    "share": 0.0,
    "rank": 106,
    "rank_if_unknown": 82
   },
   {
    "profile": "designer",
    "job_id": 18,
    "share": 0.0,
    "rank": 143,
    "rank_if_unknown": 105
   },
   {
    "profile": "designer",
    "job_id": 948,
    "share": 0.0,
    "rank": 156,
    "rank_if_unknown": 116
   },
   {
    "profile": "designer",
    "job_id": 347,
    "share": 0.0,
    "rank": 164,
    "rank_if_unknown": 129
   },
   {
    "profile": "designer",
    "job_id": 1066,
    "share": 0.0,
    "rank": 168,
    "rank_if_unknown": 133
   },
   {
    "profile": "designer",
    "job_id": 121,
    "share": 0.0,
    "rank": 169,
    "rank_if_unknown": 130
   },
   {
    "profile": "designer",
    "job_id": 698,
    "share": 0.0,
    "rank": 177,
    "rank_if_unknown": 152
   },
   {
    "profile": "designer",
    "job_id": 1157,
    "share": 0.0,
    "rank": 189,
    "rank_if_unknown": 162
   },
   {
    "profile": "designer",
    "job_id": 827,
    "share": 0.0,
    "rank": 190,
    "rank_if_unknown": 164
   },
   {
    "profile": "designer",
    "job_id": 861,
    "share": 0.0,
    "rank": 194,
    "rank_if_unknown": 174
   },
   {
    "profile": "designer",
    "job_id": 457,
    "share": 0.0,
    "rank": 195,
    "rank_if_unknown": 176
   },
   {
    "profile": "designer",
    "job_id": 19,
    "share": 0.0,
    "rank": 196,
    "rank_if_unknown": 183
   },
   {
    "profile": "designer",
    "job_id": 976,
    "share": 0.0,
    "rank": 197,
    "rank_if_unknown": 180
   },
   {
    "profile": "designer",
    "job_id": 853,
    "share": 0.0,
    "rank": 199,
    "rank_if_unknown": 199
   },
   {
    "profile": "designer",
    "job_id": 245,
    "share": 0.0,
    "rank": 200,
    "rank_if_unknown": 199
   },
   {
    "profile": "security",
    "job_id": 159,
    "share": 1.0,
    "rank": 2,
    "rank_if_unknown": 29
   },
   {
    "profile": "security",
    "job_id": 214,
    "share": 0.6666666666666666,
    "rank": 4,
    "rank_if_unknown": 18
   },
   {
    "profile": "security",
    "job_id": 893,
    "share": 1.0,
    "rank": 23,
    "rank_if_unknown": 185
   },
   {
    "profile": "security",
    "job_id": 121,
    "share": 0.0,
    "rank": 24,
    "rank_if_unknown": 14
   },
   {
    "profile": "security",
    "job_id": 483,
    "share": 0.2857142857142857,
    "rank": 31,
    "rank_if_unknown": 41
   },
   {
    "profile": "security",
    "job_id": 160,
    "share": 0.5,
    "rank": 55,
    "rank_if_unknown": 144
   },
   {
    "profile": "security",
    "job_id": 452,
    "share": 0.0,
    "rank": 66,
    "rank_if_unknown": 38
   },
   {
    "profile": "security",
    "job_id": 457,
    "share": 0.0,
    "rank": 81,
    "rank_if_unknown": 49
   },
   {
    "profile": "security",
    "job_id": 161,
    "share": 0.125,
    "rank": 92,
    "rank_if_unknown": 74
   },
   {
    "profile": "security",
    "job_id": 19,
    "share": 0.09090909090909091,
    "rank": 101,
    "rank_if_unknown": 76
   },
   {
    "profile": "security",
    "job_id": 1066,
    "share": 0.16666666666666666,
    "rank": 113,
    "rank_if_unknown": 100
   },
   {
    "profile": "security",
    "job_id": 827,
    "share": 0.07692307692307693,
    "rank": 152,
    "rank_if_unknown": 108
   },
   {
    "profile": "security",
    "job_id": 412,
    "share": 0.0,
    "rank": 166,
    "rank_if_unknown": 110
   },
   {
    "profile": "security",
    "job_id": 891,
    "share": 0.25,
    "rank": 187,
    "rank_if_unknown": 188
   },
   {
    "profile": "security",
    "job_id": 976,
    "share": 0.16666666666666666,
    "rank": 190,
    "rank_if_unknown": 189
   },
   {
    "profile": "security",
    "job_id": 989,
    "share": 0.0,
    "rank": 198,
    "rank_if_unknown": 189
   },
   {
    "profile": "security",
    "job_id": 1107,
    "share": 0.25,
    "rank": 203,
    "rank_if_unknown": 204
   },
   {
    "profile": "security",
    "job_id": 366,
    "share": 0.3333333333333333,
    "rank": 205,
    "rank_if_unknown": 208
   },
   {
    "profile": "security",
    "job_id": 698,
    "share": 0.14285714285714285,
    "rank": 206,
    "rank_if_unknown": 205
   },
   {
    "profile": "security",
    "job_id": 124,
    "share": 0.2,
    "rank": 207,
    "rank_if_unknown": 207
   },
   {
    "profile": "security",
    "job_id": 935,
    "share": 0.25,
    "rank": 208,
    "rank_if_unknown": 208
   },
   {
    "profile": "security",
    "job_id": 489,
    "share": 0.1111111111111111,
    "rank": 209,
    "rank_if_unknown": 207
   },
   {
    "profile": "security",
    "job_id": 439,
    "share": 0.2,
    "rank": 210,
    "rank_if_unknown": 209
   },
   {
    "profile": "security",
    "job_id": 18,
    "share": 0.16666666666666666,
    "rank": 211,
    "rank_if_unknown": 209
   },
   {
    "profile": "security",
    "job_id": 786,
    "share": 0.14285714285714285,
    "rank": 212,
    "rank_if_unknown": 209
   },
   {
    "profile": "security",
    "job_id": 557,
    "share": 0.1111111111111111,
    "rank": 213,
    "rank_if_unknown": 209
   },
   {
    "profile": "security",
    "job_id": 930,
    "share": 0.1,
    "rank": 214,
    "rank_if_unknown": 209
   },
   {
    "profile": "security",
    "job_id": 443,
    "share": 0.1,
    "rank": 215,
    "rank_if_unknown": 209
   },
   {
    "profile": "security",
    "job_id": 97,
    "share": 0.16666666666666666,
    "rank": 216,
    "rank_if_unknown": 216
   },
   {
    "profile": "security",
    "job_id": 772,
    "share": 0.125,
    "rank": 217,
    "rank_if_unknown": 216
   },
   {
    "profile": "security",
    "job_id": 773,
    "share": 0.0,
    "rank": 218,
    "rank_if_unknown": 216
   },
   {
    "profile": "accountant",
    "job_id": 5,
    "share": 0.0,
    "rank": 10,
    "rank_if_unknown": 8
   },
   {
    "profile": "accountant",
    "job_id": 609,
    "share": 0.0,
    "rank": 65,
    "rank_if_unknown": 49
   },
   {
    "profile": "accountant",
    "job_id": 948,
    "share": 0.0,
    "rank": 67,
    "rank_if_unknown": 49
   },
   {
    "profile": "accountant",
    "job_id": 121,
    "share": 0.0,
    "rank": 72,
    "rank_if_unknown": 55
   },
   {
    "profile": "accountant",
    "job_id": 991,
    "share": 0.2857142857142857,
    "rank": 90,
    "rank_if_unknown": 107
   },
   {
    "profile": "accountant",
    "job_id": 1091,
    "share": 0.0,
    "rank": 92,
    "rank_if_unknown": 60
   },
   {
    "profile": "accountant",
    "job_id": 1,
    "share": 0.6666666666666666,
    "rank": 93,
    "rank_if_unknown": 179
   },
   {
    "profile": "accountant",
    "job_id": 704,
    "share": 1.0,
    "rank": 119,
    "rank_if_unknown": 201
   },
   {
    "profile": "accountant",
    "job_id": 30,
    "share": 0.0,
    "rank": 148,
    "rank_if_unknown": 101
   },
   {
    "profile": "accountant",
    "job_id": 930,
    "share": 0.0,
    "rank": 157,
    "rank_if_unknown": 120
   },
   {
    "profile": "accountant",
    "job_id": 1210,
    "share": 0.0,
    "rank": 162,
    "rank_if_unknown": 125
   },
   {
    "profile": "accountant",
    "job_id": 55,
    "share": 0.0,
    "rank": 179,
    "rank_if_unknown": 146
   },
   {
    "profile": "accountant",
    "job_id": 97,
    "share": 0.0,
    "rank": 198,
    "rank_if_unknown": 179
   },
   {
    "profile": "accountant",
    "job_id": 891,
    "share": 0.25,
    "rank": 199,
    "rank_if_unknown": 199
   },
   {
    "profile": "accountant",
    "job_id": 462,
    "share": 0.2,
    "rank": 202,
    "rank_if_unknown": 202
   },
   {
    "profile": "accountant",
    "job_id": 773,
    "share": 0.3333333333333333,
    "rank": 204,
    "rank_if_unknown": 204
   },
   {
    "profile": "student",
    "job_id": 698,
    "share": 0.2857142857142857,
    "rank": 9,
    "rank_if_unknown": 12
   },
   {
    "profile": "student",
    "job_id": 124,
    "share": 0.4,
    "rank": 15,
    "rank_if_unknown": 24
   },
   {
    "profile": "student",
    "job_id": 893,
    "share": 1.0,
    "rank": 16,
    "rank_if_unknown": 70
   },
   {
    "profile": "student",
    "job_id": 557,
    "share": 0.05555555555555555,
    "rank": 17,
    "rank_if_unknown": 11
   },
   {
    "profile": "student",
    "job_id": 366,
    "share": 0.6666666666666666,
    "rank": 20,
    "rank_if_unknown": 40
   },
   {
    "profile": "student",
    "job_id": 159,
    "share": 1.0,
    "rank": 58,
    "rank_if_unknown": 188
   },
   {
    "profile": "student",
    "job_id": 16,
    "share": 0.0,
    "rank": 62,
    "rank_if_unknown": 41
   },
   {
    "profile": "student",
    "job_id": 935,
    "share": 0.25,
    "rank": 73,
    "rank_if_unknown": 83
   },
   {
    "profile": "student",
    "job_id": 439,
    "share": 0.4,
    "rank": 87,
    "rank_if_unknown": 121
   },
   {
    "profile": "student",
    "job_id": 1012,
    "share": 0.0,
    "rank": 91,
    "rank_if_unknown": 61
   },
   {
    "profile": "student",
    "job_id": 161,
    "share": 0.125,
    "rank": 104,
    "rank_if_unknown": 85
   },
   {
    "profile": "student",
    "job_id": 97,
    "share": 0.3333333333333333,
    "rank": 117,
    "rank_if_unknown": 141
   },
   {
    "profile": "student",
    "job_id": 827,
    "share": 0.07692307692307693,
    "rank": 134,
    "rank_if_unknown": 109
   },
   {
    "profile": "student",
    "job_id": 773,
    "share": 0.0,
    "rank": 139,
    "rank_if_unknown": 132
   },
   {
    "profile": "student",
    "job_id": 150,
    "share": 0.0,
    "rank": 179,
    "rank_if_unknown": 137
   },
   {
    "profile": "student",
    "job_id": 891,
    "share": 0.5,
    "rank": 181,
    "rank_if_unknown": 204
   },
   {
    "profile": "student",
    "job_id": 772,
    "share": 0.125,
    "rank": 182,
    "rank_if_unknown": 174
   },
   {
    "profile": "student",
    "job_id": 786,
    "share": 0.14285714285714285,
    "rank": 195,
    "rank_if_unknown": 194
   },
   {
    "profile": "student",
    "job_id": 412,
    "share": 0.0,
    "rank": 200,
    "rank_if_unknown": 189
   },
   {
    "profile": "student",
    "job_id": 121,
    "share": 0.0,
    "rank": 202,
    "rank_if_unknown": 182
   },
   {
    "profile": "student",
    "job_id": 160,
    "share": 0.0,
    "rank": 205,
    "rank_if_unknown": 195
   },
   {
    "profile": "student",
    "job_id": 1107,
    "share": 0.125,
    "rank": 206,
    "rank_if_unknown": 203
   },
   {
    "profile": "student",
    "job_id": 177,
    "share": 0.0,
    "rank": 207,
    "rank_if_unknown": 199
   },
   {
    "profile": "student",
    "job_id": 452,
    "share": 0.0,
    "rank": 208,
    "rank_if_unknown": 204
   },
   {
    "profile": "student",
    "job_id": 976,
    "share": 0.16666666666666666,
    "rank": 209,
    "rank_if_unknown": 207
   },
   {
    "profile": "student",
    "job_id": 483,
    "share": 0.14285714285714285,
    "rank": 210,
    "rank_if_unknown": 210
   },
   {
    "profile": "student",
    "job_id": 462,
    "share": 0.2,
    "rank": 211,
    "rank_if_unknown": 211
   },
   {
    "profile": "student",
    "job_id": 1,
    "share": 0.0,
    "rank": 212,
    "rank_if_unknown": 212
   },
   {
    "profile": "student",
    "job_id": 489,
    "share": 0.1111111111111111,
    "rank": 213,
    "rank_if_unknown": 213
   }
  ]
 }
}
```

Per-unit rows (keys ending in `_rows`) are only in the JSON file.

## Metric definitions

- **ndcg_fit / ndcg_role**: NDCG at 10 on the fit grade (role, 0 in a wrong place, one lower at a wrong level) and on the role grade alone
- **precision_fit / recall_fit**: top-grade fit jobs in the top 10 / of all judged
- **unjudged**: jobs in the top 10 without a judgement (must be 0 to report a score)
- **after**: after simulated saves and dismissals; those jobs are removed from the ranking AND from the ideal order
- **coverage**: different jobs shown / jobs shown over all candidates

## Where the labels come from

- recommendation_profiles: no labels (inputs only). 8 with the original project's titles and skills; places, pay and 2 more profiles added on 2026-12-20
- recommendation_labels_ai_v2: AI-generated labels. recommendation_labels_ai (2026-12-20) plus judgements added blind by Claude on 2026-12-22; the earlier version is kept unchanged for the historical results

## Limitations

- recommendation_profiles: invented, not real users
- recommendation_profiles: 10 profiles: intervals are wide
- recommendation_labels_ai_v2: not reviewed by a human
- recommendation_labels_ai_v2: place and level are also weighted ranking features, which may favour the weighted ranking
- interactions are simulated from AI labels, not real users
