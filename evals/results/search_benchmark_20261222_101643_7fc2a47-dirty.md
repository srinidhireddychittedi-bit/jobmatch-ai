# search_benchmark: search_benchmark/default

2026-12-22T10:16:43+00:00, commit `7fc2a47-dirty` (uncommitted changes), corpus `ac6aa4ed1f2a-f30d444a41df`, seed 0.

Datasets: `search_benchmark_queries@a435f8f55bf1`, `search_labels@8c15f8e24b9d`, `search_labels_7b_ai@63ac09f05a69`

Counts: examples 80, scored 73, excluded 7, failed 0

## Results

```json
{
 "summary": {
  "development": {
   "queries_scored": 43,
   "queries_without_relevant": 1,
   "methods": {
    "fulltext": {
     "ndcg@5": 0.5187609736983411,
     "ndcg@10": 0.49680139481317603,
     "precision@5": 0.3813953488372093,
     "precision@10": 0.29534883720930233,
     "recall@5": 0.2112493252437081,
     "recall@10": 0.36456056147883514,
     "mrr": 0.6415343915343915,
     "judged@10": 1.0,
     "relevant_shown@10": 0.5348837209302325
    },
    "vector": {
     "ndcg@5": 0.6459381734245351,
     "ndcg@10": 0.6096916064288656,
     "precision@5": 0.4790697674418605,
     "precision@10": 0.3511627906976744,
     "recall@5": 0.2812097910925133,
     "recall@10": 0.4698233914802202,
     "mrr": 0.7396825396825397,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6348837209302326
    },
    "hybrid": {
     "ndcg@5": 0.6559069345917732,
     "ndcg@10": 0.6602284629909442,
     "precision@5": 0.48372093023255813,
     "precision@10": 0.3976744186046512,
     "recall@5": 0.2976275540219448,
     "recall@10": 0.5219666678263235,
     "mrr": 0.7928571428571428,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6953488372093023
    },
    "hybrid_rerank": {
     "ndcg@5": 0.6565470683222556,
     "ndcg@10": 0.6495568430562336,
     "precision@5": 0.4976744186046512,
     "precision@10": 0.40232558139534885,
     "recall@5": 0.2850248014554184,
     "recall@10": 0.49525427878817313,
     "mrr": 0.7472883597883598,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6790697674418604
    },
    "hybrid_k10": {
     "ndcg@5": 0.6701784911108535,
     "ndcg@10": 0.6639021128722958,
     "precision@5": 0.5209302325581396,
     "precision@10": 0.40232558139534885,
     "recall@5": 0.287349318024121,
     "recall@10": 0.5212747013340835,
     "mrr": 0.7936507936507937,
     "judged@10": 1.0,
     "relevant_shown@10": 0.7000000000000001
    },
    "hybrid_k30": {
     "ndcg@5": 0.6599078661022311,
     "ndcg@10": 0.6608293582610307,
     "precision@5": 0.49302325581395345,
     "precision@10": 0.40232558139534885,
     "recall@5": 0.29551338911708225,
     "recall@10": 0.5187631648829185,
     "mrr": 0.8007936507936508,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6930232558139535
    },
    "hybrid_k100": {
     "ndcg@5": 0.6583051338765141,
     "ndcg@10": 0.6596038510796239,
     "precision@5": 0.4883720930232558,
     "precision@10": 0.3976744186046512,
     "recall@5": 0.2976275540219448,
     "recall@10": 0.5198525029214609,
     "mrr": 0.7928571428571428,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6930232558139535
    },
    "hybrid_lexical_gate": {
     "ndcg@5": 0.5886601997929362,
     "ndcg@10": 0.5596688653310469,
     "precision@5": 0.4418604651162791,
     "precision@10": 0.32790697674418606,
     "recall@5": 0.24718677824358462,
     "recall@10": 0.415954777875618,
     "mrr": 0.7071428571428571,
     "judged@10": 1.0,
     "relevant_shown@10": 0.5767441860465117
    }
   }
  },
  "final": {
   "queries_scored": 30,
   "queries_without_relevant": 6,
   "methods": {
    "fulltext": {
     "ndcg@5": 0.5231171367002996,
     "ndcg@10": 0.5222320357961858,
     "precision@5": 0.35333333333333333,
     "precision@10": 0.28,
     "recall@5": 0.2641842660263713,
     "recall@10": 0.39895579079789606,
     "mrr": 0.7226757369614513,
     "judged@10": 1.0,
     "relevant_shown@10": 0.43666666666666665
    },
    "vector": {
     "ndcg@5": 0.583030311713004,
     "ndcg@10": 0.6219435708311088,
     "precision@5": 0.32,
     "precision@10": 0.25666666666666665,
     "recall@5": 0.33163998769261926,
     "recall@10": 0.564849395244132,
     "mrr": 0.6626984126984127,
     "judged@10": 1.0,
     "relevant_shown@10": 0.58
    },
    "hybrid": {
     "ndcg@5": 0.7195515432985069,
     "ndcg@10": 0.7464804346072389,
     "precision@5": 0.4266666666666667,
     "precision@10": 0.3,
     "recall@5": 0.3841215801742118,
     "recall@10": 0.6358359087306457,
     "mrr": 0.8452380952380952,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6433333333333333
    },
    "hybrid_rerank": {
     "ndcg@5": 0.5963832415657825,
     "ndcg@10": 0.6703061191397964,
     "precision@5": 0.38666666666666666,
     "precision@10": 0.3233333333333333,
     "recall@5": 0.2827343270764323,
     "recall@10": 0.5869197031039136,
     "mrr": 0.7873015873015874,
     "judged@10": 1.0,
     "relevant_shown@10": 0.59
    },
    "hybrid_k10": {
     "ndcg@5": 0.7099021057165824,
     "ndcg@10": 0.7395127006941522,
     "precision@5": 0.4066666666666666,
     "precision@10": 0.30333333333333334,
     "recall@5": 0.38979498084761244,
     "recall@10": 0.6317333446280815,
     "mrr": 0.8666666666666666,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6366666666666667
    },
    "hybrid_k30": {
     "ndcg@5": 0.7133481191061998,
     "ndcg@10": 0.7445543261526761,
     "precision@5": 0.41333333333333333,
     "precision@10": 0.30333333333333334,
     "recall@5": 0.38331349936613096,
     "recall@10": 0.6343544272491641,
     "mrr": 0.8452380952380952,
     "judged@10": 1.0,
     "relevant_shown@10": 0.64
    },
    "hybrid_k100": {
     "ndcg@5": 0.7195515432985069,
     "ndcg@10": 0.7464804346072389,
     "precision@5": 0.4266666666666667,
     "precision@10": 0.3,
     "recall@5": 0.3841215801742118,
     "recall@10": 0.6358359087306457,
     "mrr": 0.8452380952380952,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6433333333333333
    },
    "hybrid_lexical_gate": {
     "ndcg@5": 0.6959863075634511,
     "ndcg@10": 0.6809392302104252,
     "precision@5": 0.41333333333333333,
     "precision@10": 0.2866666666666667,
     "recall@5": 0.3743694512115565,
     "recall@10": 0.5337136255557308,
     "mrr": 0.8428571428571429,
     "judged@10": 1.0,
     "relevant_shown@10": 0.5466666666666666
    }
   }
  },
  "all": {
   "queries_scored": 73,
   "queries_without_relevant": 7,
   "methods": {
    "fulltext": {
     "ndcg@5": 0.5205511776717486,
     "ndcg@10": 0.5072523431623581,
     "precision@5": 0.3698630136986301,
     "precision@10": 0.289041095890411,
     "recall@5": 0.23300341049685735,
     "recall@10": 0.37869558722639446,
     "mrr": 0.6685815066767448,
     "judged@10": 1.0,
     "relevant_shown@10": 0.4945205479452055
    },
    "vector": {
     "ndcg@5": 0.6200856275156867,
     "ndcg@10": 0.6147266602928012,
     "precision@5": 0.41369863013698627,
     "precision@10": 0.31232876712328766,
     "recall@5": 0.301934529421324,
     "recall@10": 0.5088751738489511,
     "mrr": 0.714021164021164,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6123287671232878
    },
    "hybrid": {
     "ndcg@5": 0.6820622532383761,
     "ndcg@10": 0.695674478723668,
     "precision@5": 0.4602739726027397,
     "precision@10": 0.3575342465753425,
     "recall@5": 0.33317304422150656,
     "recall@10": 0.5687622462801545,
     "mrr": 0.8103174603174603,
     "judged@10": 1.0,
     "relevant_shown@10": 0.673972602739726
    },
    "hybrid_rerank": {
     "ndcg@5": 0.6318222080113762,
     "ndcg@10": 0.6580839428166018,
     "precision@5": 0.4520547945205479,
     "precision@10": 0.3698630136986301,
     "recall@5": 0.2840835106147392,
     "recall@10": 0.5329250011097103,
     "mrr": 0.760626102292769,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6424657534246575
    },
    "hybrid_k10": {
     "ndcg@5": 0.6865032642364955,
     "ndcg@10": 0.6949749571826478,
     "precision@5": 0.473972602739726,
     "precision@10": 0.3616438356164383,
     "recall@5": 0.3294502753488435,
     "recall@10": 0.5666686643316169,
     "mrr": 0.8179894179894179,
     "judged@10": 1.0,
     "relevant_shown@10": 0.673972602739726
    },
    "hybrid_k30": {
     "ndcg@5": 0.6818696139120811,
     "ndcg@10": 0.6952368793123919,
     "precision@5": 0.4602739726027397,
     "precision@10": 0.3616438356164383,
     "recall@5": 0.3315956262057324,
     "recall@10": 0.5662664233895948,
     "mrr": 0.8156084656084656,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6712328767123288
    },
    "hybrid_k100": {
     "ndcg@5": 0.6834748911732235,
     "ndcg@10": 0.6953065566389178,
     "precision@5": 0.46301369863013697,
     "precision@10": 0.3575342465753425,
     "recall@5": 0.33317304422150656,
     "recall@10": 0.5675169162677013,
     "mrr": 0.8103174603174603,
     "judged@10": 1.0,
     "relevant_shown@10": 0.6726027397260275
    },
    "hybrid_lexical_gate": {
     "ndcg@5": 0.6327668194246546,
     "ndcg@10": 0.6095060015828462,
     "precision@5": 0.4301369863013699,
     "precision@10": 0.31095890410958904,
     "recall@5": 0.2994536301482306,
     "recall@10": 0.46434882486744516,
     "mrr": 0.7523809523809524,
     "judged@10": 1.0,
     "relevant_shown@10": 0.5643835616438356
    }
   }
  }
 },
 "chosen_on_development": "hybrid_k10",
 "comparisons": {
  "development (exploratory)": {
   "hybrid - vector": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.6602284629909442,
    "mean_b": 0.6096916064288656,
    "difference": 0.05053685656207858,
    "ci95": [
     -0.004204839514996929,
     0.11007066975761909
    ],
    "relative": 0.08288921157712356,
    "wins_ties_losses": [
     22,
     5,
     16
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": 2.173084832169379,
     "top3_gain": 1.5261622337073333,
     "top3_share": 0.7023021886282156,
     "largest": [
      [
       "q33",
       0.646
      ],
      [
       "q25",
       0.492
      ],
      [
       "q21",
       0.389
      ]
     ],
     "smallest": [
      [
       "q43",
       -0.196
      ],
      [
       "q17",
       -0.26
      ],
      [
       "q30",
       -0.417
      ]
     ]
    }
   },
   "hybrid - fulltext": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.6602284629909442,
    "mean_b": 0.49680139481317603,
    "difference": 0.16342706817776814,
    "ci95": [
     0.09983019235892443,
     0.23297901204785293
    ],
    "relative": 0.3289585534260134,
    "wins_ties_losses": [
     35,
     0,
     8
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": 7.02736393164403,
     "top3_gain": 2.13317299992803,
     "top3_share": 0.3035523733618533,
     "largest": [
      [
       "q34",
       0.827
      ],
      [
       "q19",
       0.671
      ],
      [
       "q24",
       0.634
      ]
     ],
     "smallest": [
      [
       "q26",
       -0.101
      ],
      [
       "q02",
       -0.156
      ],
      [
       "q30",
       -0.203
      ]
     ]
    }
   },
   "hybrid_rerank - hybrid": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.6495568430562336,
    "mean_b": 0.6602284629909442,
    "difference": -0.010671619934710606,
    "ci95": [
     -0.06486375554497195,
     0.039373396887109224
    ],
    "relative": -0.01616352601093022,
    "wins_ties_losses": [
     20,
     1,
     22
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": -0.458879657192556,
     "top3_gain": 0.8774460651699957,
     "top3_share": null,
     "largest": [
      [
       "q30",
       0.407
      ],
      [
       "q01",
       0.259
      ],
      [
       "q13",
       0.211
      ]
     ],
     "smallest": [
      [
       "q14",
       -0.334
      ],
      [
       "q35",
       -0.427
      ],
      [
       "q33",
       -0.576
      ]
     ]
    }
   },
   "hybrid_k10 - hybrid": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.6639021128722958,
    "mean_b": 0.6602284629909442,
    "difference": 0.00367364988135174,
    "ci95": [
     -0.03174989046912635,
     0.02773818273387435
    ],
    "relative": 0.005564210098894401,
    "wins_ties_losses": [
     19,
     15,
     9
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": 0.15796694489812482,
     "top3_gain": 0.4085199666169962,
     "top3_share": 2.5861104478563957,
     "largest": [
      [
       "q31",
       0.148
      ],
      [
       "q30",
       0.134
      ],
      [
       "q11",
       0.127
      ]
     ],
     "smallest": [
      [
       "q21",
       -0.059
      ],
      [
       "q25",
       -0.067
      ],
      [
       "q33",
       -0.569
      ]
     ]
    }
   },
   "hybrid_k30 - hybrid": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.6608293582610307,
    "mean_b": 0.6602284629909442,
    "difference": 0.0006008952700865544,
    "ci95": [
     -0.009789526831991512,
     0.009165409378822285
    ],
    "relative": 0.0009101323311091427,
    "wins_ties_losses": [
     8,
     27,
     8
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": 0.02583849661372184,
     "top3_gain": 0.19251026476710076,
     "top3_share": 7.450521121452009,
     "largest": [
      [
       "q03",
       0.066
      ],
      [
       "q04",
       0.064
      ],
      [
       "q01",
       0.062
      ]
     ],
     "smallest": [
      [
       "q05",
       -0.03
      ],
      [
       "q26",
       -0.031
      ],
      [
       "q33",
       -0.157
      ]
     ]
    }
   },
   "hybrid_k100 - hybrid": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.6596038510796239,
    "mean_b": 0.6602284629909442,
    "difference": -0.0006246119113201612,
    "ci95": [
     -0.002875192267638275,
     0.0013337242116106527
    ],
    "relative": -0.000946054201435918,
    "wins_ties_losses": [
     2,
     37,
     4
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": -0.02685831218676693,
     "top3_gain": 0.024938827671923125,
     "top3_share": null,
     "largest": [
      [
       "q33",
       0.023
      ],
      [
       "q07",
       0.002
      ],
      [
       "q16",
       0.0
      ]
     ],
     "smallest": [
      [
       "q25",
       -0.004
      ],
      [
       "q01",
       -0.007
      ],
      [
       "q29",
       -0.039
      ]
     ]
    }
   },
   "hybrid_lexical_gate - hybrid": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.5596688653310469,
    "mean_b": 0.6602284629909442,
    "difference": -0.10055959765989732,
    "ci95": [
     -0.16410635134652063,
     -0.045885145321444804
    ],
    "relative": -0.15231030362481754,
    "wins_ties_losses": [
     10,
     9,
     24
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": -4.324062699375585,
     "top3_gain": 0.19221299249607313,
     "top3_share": null,
     "largest": [
      [
       "q30",
       0.066
      ],
      [
       "q26",
       0.066
      ],
      [
       "q14",
       0.06
      ]
     ],
     "smallest": [
      [
       "q24",
       -0.634
      ],
      [
       "q19",
       -0.671
      ],
      [
       "q34",
       -0.827
      ]
     ]
    }
   },
   "vector - fulltext": {
    "units": 43,
    "left_out": 0,
    "mean_a": 0.6096916064288656,
    "mean_b": 0.49680139481317603,
    "difference": 0.11289021161568956,
    "ci95": [
     0.028992755107061684,
     0.20062450111461358
    ],
    "relative": 0.22723408749313664,
    "wins_ties_losses": [
     25,
     0,
     18
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": 4.854279099474651,
     "top3_gain": 2.3483404318369887,
     "top3_share": 0.48376708131412044,
     "largest": [
      [
       "q34",
       0.913
      ],
      [
       "q19",
       0.728
      ],
      [
       "q24",
       0.708
      ]
     ],
     "smallest": [
      [
       "q21",
       -0.246
      ],
      [
       "q35",
       -0.305
      ],
      [
       "q25",
       -0.31
      ]
     ]
    }
   }
  },
  "final (confirmatory)": {
   "hybrid - vector": {
    "units": 30,
    "left_out": 0,
    "mean_a": 0.7464804346072389,
    "mean_b": 0.6219435708311088,
    "difference": 0.12453686377612995,
    "ci95": [
     0.04893118342147746,
     0.2095993253336329
    ],
    "relative": 0.20023820426298516,
    "wins_ties_losses": [
     18,
     7,
     5
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": 3.7361059132838985,
     "top3_gain": 2.0679457729521595,
     "top3_share": 0.5535029843772582,
     "largest": [
      [
       "q69",
       0.776
      ],
      [
       "q73",
       0.668
      ],
      [
       "q55",
       0.623
      ]
     ],
     "smallest": [
      [
       "q57",
       -0.041
      ],
      [
       "q48",
       -0.158
      ],
      [
       "q50",
       -0.212
      ]
     ]
    }
   },
   "hybrid - fulltext": {
    "units": 30,
    "left_out": 0,
    "mean_a": 0.7464804346072389,
    "mean_b": 0.5222320357961858,
    "difference": 0.22424839881105305,
    "ci95": [
     0.13489918913630733,
     0.3195797874223956
    ],
    "relative": 0.4294037581765122,
    "wins_ties_losses": [
     22,
     4,
     4
    ],
    "interval_excludes_zero": true,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": 6.727451964331592,
     "top3_gain": 2.331312482469774,
     "top3_share": 0.3465372171856752,
     "largest": [
      [
       "q64",
       0.798
      ],
      [
       "q66",
       0.797
      ],
      [
       "q58",
       0.737
      ]
     ],
     "smallest": [
      [
       "q65",
       -0.019
      ],
      [
       "q46",
       -0.022
      ],
      [
       "q60",
       -0.24
      ]
     ]
    }
   },
   "hybrid_rerank - hybrid": {
    "units": 30,
    "left_out": 0,
    "mean_a": 0.6703061191397964,
    "mean_b": 0.7464804346072389,
    "difference": -0.07617431546744248,
    "ci95": [
     -0.20161903343946577,
     0.039198052352211965
    ],
    "relative": -0.1020446242606769,
    "wins_ties_losses": [
     13,
     2,
     15
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": -2.285229464023274,
     "top3_gain": 1.2064989337079808,
     "top3_share": null,
     "largest": [
      [
       "q60",
       0.469
      ],
      [
       "q50",
       0.37
      ],
      [
       "q51",
       0.367
      ]
     ],
     "smallest": [
      [
       "q55",
       -0.645
      ],
      [
       "q70",
       -0.78
      ],
      [
       "q69",
       -0.984
      ]
     ]
    }
   },
   "hybrid_k10 - hybrid": {
    "units": 30,
    "left_out": 0,
    "mean_a": 0.7395127006941522,
    "mean_b": 0.7464804346072389,
    "difference": -0.0069677339130867644,
    "ci95": [
     -0.03839119168515313,
     0.020925703841675185
    ],
    "relative": -0.009334114586342562,
    "wins_ties_losses": [
     6,
     16,
     8
    ],
    "interval_excludes_zero": false,
    "too_few_units": false,
    "seed": 0,
    "rounds": 10000,
    "concentration": {
     "total_gain": -0.20903201739260294,
     "top3_gain": 0.3734111630814896,
     "top3_share": null,
     "largest": [
      [
       "q61",
       0.142
      ],
      [
       "q67",
       0.134
      ],
      [
       "q51",
       0.098
      ]
     ],
     "smallest": [
      [
       "q62",
       -0.106
      ],
      [
       "q69",
       -0.206
      ],
      [
       "q54",
       -0.297
      ]
     ]
    }
   }
  }
 },
 "subgroups_all_queries": {
  "kind": {
   "hybrid - vector": {
    "ambiguous": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.775245025106297,
     "mean_b": 0.5055312367678091,
     "difference": 0.26971378833848786,
     "ci95": [
      0.0811177917876664,
      0.47165366626409677
     ],
     "relative": 0.5335254653361166,
     "wins_ties_losses": [
      6,
      0,
      2
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "exact_title": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.9231335063146608,
     "mean_b": 0.9565030111164268,
     "difference": -0.03336950480176595,
     "ci95": [
      -0.11862039891313075,
      0.0313507610378774
     ],
     "relative": -0.03488698353684971,
     "wins_ties_losses": [
      1,
      1,
      2
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "keyword": {
     "units": 12,
     "left_out": 0,
     "mean_a": 0.8468851285083177,
     "mean_b": 0.8371817042513735,
     "difference": 0.009703424256944149,
     "ci95": [
      -0.04607889701431514,
      0.0687075774193421
     ],
     "relative": 0.011590583272028342,
     "wins_ties_losses": [
      6,
      1,
      5
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "location": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.7747332255348982,
     "mean_b": 0.7688629338995715,
     "difference": 0.005870291635326652,
     "ci95": [
      -0.028684467010877346,
      0.04042505028153065
     ],
     "relative": 0.007635030089893014,
     "wins_ties_losses": [
      1,
      0,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "mixed": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.6774090853766114,
     "mean_b": 0.6668039492762924,
     "difference": 0.010605136100318976,
     "ci95": [
      -0.14998460422290677,
      0.18291386062113388
     ],
     "relative": 0.01590442904819195,
     "wins_ties_losses": [
      4,
      0,
      4
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "multi_constraint": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.4593532453735542,
     "mean_b": 0.46060517138560764,
     "difference": -0.001251926012053442,
     "ci95": [
      -0.03046099590919707,
      0.026705217873036743
     ],
     "relative": -0.0027180025102353,
     "wins_ties_losses": [
      1,
      2,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "multilingual": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.7285144905884252,
     "mean_b": 0.5481755788681089,
     "difference": 0.18033891172031644,
     "ci95": [
      0.0,
      0.5013182261403573
     ],
     "relative": 0.3289802002721212,
     "wins_ties_losses": [
      2,
      2,
      0
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "pair_de": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.43113200151788106,
     "mean_b": 0.3400919925915703,
     "difference": 0.0910400089263108,
     "ci95": [
      0.0236419245236293,
      0.17636876971715834
     ],
     "relative": 0.2676923035810616,
     "wins_ties_losses": [
      3,
      1,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "pair_en": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.4254877937941456,
     "mean_b": 0.4261467288184614,
     "difference": -0.0006589350243157988,
     "ci95": [
      -0.1331465701352299,
      0.10384762852965895
     ],
     "relative": -0.001546263246330128,
     "wins_ties_losses": [
      2,
      1,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "paraphrase": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.6013307029695626,
     "mean_b": 0.5651879132876242,
     "difference": 0.036142789681938334,
     "ci95": [
      -0.13472474060916612,
      0.16428388798469706
     ],
     "relative": 0.06394827071177168,
     "wins_ties_losses": [
      3,
      0,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "remote": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.6027868683231492,
     "mean_b": 0.5032576536727187,
     "difference": 0.09952921465043046,
     "ci95": [
      0.04829891838416911,
      0.15075951091669182
     ],
     "relative": 0.19776989763409908,
     "wins_ties_losses": [
      2,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "salary": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.8193543138827798,
     "mean_b": 0.7187182051123717,
     "difference": 0.10063610877040802,
     "ci95": [
      0.0,
      0.20127221754081603
     ],
     "relative": 0.14002164972942843,
     "wins_ties_losses": [
      1,
      1,
      0
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "semantic": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.594372410185532,
     "mean_b": 0.5386813821182922,
     "difference": 0.05569102806723982,
     "ci95": [
      -0.0540116952641949,
      0.17189672391700417
     ],
     "relative": 0.1033839852571892,
     "wins_ties_losses": [
      4,
      2,
      4
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "seniority": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.792877028467643,
     "mean_b": 0.5644796306571063,
     "difference": 0.2283973978105367,
     "ci95": [
      0.0,
      0.4567947956210734
     ],
     "relative": 0.40461583626084274,
     "wins_ties_losses": [
      1,
      1,
      0
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "skill": {
     "units": 3,
     "left_out": 0,
     "mean_a": 0.9337828614531695,
     "mean_b": 0.5886306699558462,
     "difference": 0.34515219149732324,
     "ci95": [
      0.10913300590372288,
      0.6232415384083642
     ],
     "relative": 0.5863646070688322,
     "wins_ties_losses": [
      3,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "hybrid - fulltext": {
    "ambiguous": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.775245025106297,
     "mean_b": 0.5267658708226732,
     "difference": 0.24847915428362377,
     "ci95": [
      0.05663625122582026,
      0.46878015587572597
     ],
     "relative": 0.4717070107362177,
     "wins_ties_losses": [
      5,
      2,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "exact_title": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.9231335063146608,
     "mean_b": 0.9084572129838852,
     "difference": 0.014676293330775636,
     "ci95": [
      -0.011073118379229918,
      0.04153695621808784
     ],
     "relative": 0.01615518388870558,
     "wins_ties_losses": [
      2,
      1,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "keyword": {
     "units": 12,
     "left_out": 0,
     "mean_a": 0.8468851285083177,
     "mean_b": 0.8182113490188955,
     "difference": 0.028673779489422204,
     "ci95": [
      -0.017865282721668176,
      0.07543220138953936
     ],
     "relative": 0.03504446561857702,
     "wins_ties_losses": [
      9,
      0,
      3
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "location": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.7747332255348982,
     "mean_b": 0.5650564764268521,
     "difference": 0.20967674910804607,
     "ci95": [
      -0.0023698559493667837,
      0.4217233541654589
     ],
     "relative": 0.3710721987188642,
     "wins_ties_losses": [
      1,
      0,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "mixed": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.6774090853766114,
     "mean_b": 0.529979506673934,
     "difference": 0.1474295787026774,
     "ci95": [
      -0.018458032385563906,
      0.3321617021524261
     ],
     "relative": 0.27817977270087607,
     "wins_ties_losses": [
      5,
      0,
      3
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "multi_constraint": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.4593532453735542,
     "mean_b": 0.28371147607200886,
     "difference": 0.17564176930154535,
     "ci95": [
      -0.12868886485796333,
      0.5524062066450548
     ],
     "relative": 0.6190858816615711,
     "wins_ties_losses": [
      2,
      1,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "multilingual": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.7285144905884252,
     "mean_b": 0.3420094943329974,
     "difference": 0.3865049962554279,
     "ci95": [
      0.21679164631607148,
      0.561170431145966
     ],
     "relative": 1.1301001950522096,
     "wins_ties_losses": [
      4,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "pair_de": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.43113200151788106,
     "mean_b": 0.2867338802344285,
     "difference": 0.14439812128345259,
     "ci95": [
      0.10280042265777338,
      0.1859958199091318
     ],
     "relative": 0.5035963003932262,
     "wins_ties_losses": [
      4,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "pair_en": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.4254877937941456,
     "mean_b": 0.30158535120440666,
     "difference": 0.12390244258973891,
     "ci95": [
      -0.019004048928497302,
      0.2668089341079751
     ],
     "relative": 0.4108370718104311,
     "wins_ties_losses": [
      3,
      0,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "paraphrase": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.6013307029695626,
     "mean_b": 0.4108436341249285,
     "difference": 0.190487068844634,
     "ci95": [
      0.07601683274995144,
      0.3523444946285417
     ],
     "relative": 0.46364858311693125,
     "wins_ties_losses": [
      4,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "remote": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.6027868683231492,
     "mean_b": 0.38137139407478476,
     "difference": 0.22141547424836439,
     "ci95": [
      0.1925464888092569,
      0.25028445968747187
     ],
     "relative": 0.5805770377338424,
     "wins_ties_losses": [
      2,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "salary": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.8193543138827798,
     "mean_b": 0.3485569608189334,
     "difference": 0.4707973530638464,
     "ci95": [
      0.1440779382001991,
      0.7975167679274937
     ],
     "relative": 1.3507042061581833,
     "wins_ties_losses": [
      2,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "semantic": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.594372410185532,
     "mean_b": 0.3085648183715085,
     "difference": 0.28580759181402354,
     "ci95": [
      0.1718706310174831,
      0.4139190079681684
     ],
     "relative": 0.9262481488408522,
     "wins_ties_losses": [
      10,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "seniority": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.792877028467643,
     "mean_b": 0.40361558501758893,
     "difference": 0.389261443450054,
     "ci95": [
      -0.018731218782099157,
      0.7972541056822071
     ],
     "relative": 0.964436106779897,
     "wins_ties_losses": [
      1,
      0,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "skill": {
     "units": 3,
     "left_out": 0,
     "mean_a": 0.9337828614531695,
     "mean_b": 0.7135695434835058,
     "difference": 0.22021331796966379,
     "ci95": [
      0.08537754938024256,
      0.38852647257634376
     ],
     "relative": 0.30860806767988697,
     "wins_ties_losses": [
      3,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "hybrid_rerank - hybrid": {
    "ambiguous": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.4330954194293359,
     "mean_b": 0.775245025106297,
     "difference": -0.34214960567696107,
     "ci95": [
      -0.6125877869690333,
      -0.07951028032849253
     ],
     "relative": -0.4413438262696978,
     "wins_ties_losses": [
      1,
      2,
      5
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "exact_title": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.9878413374974824,
     "mean_b": 0.9231335063146608,
     "difference": 0.06470783118282153,
     "ci95": [
      0.006672518133190031,
      0.16303282076966458
     ],
     "relative": 0.07009585367684087,
     "wins_ties_losses": [
      3,
      1,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "keyword": {
     "units": 12,
     "left_out": 0,
     "mean_a": 0.8558088559529232,
     "mean_b": 0.8468851285083177,
     "difference": 0.00892372744460552,
     "ci95": [
      -0.047902462435697186,
      0.06978791612032835
     ],
     "relative": 0.010537116716553462,
     "wins_ties_losses": [
      5,
      0,
      7
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "location": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.9172256071807461,
     "mean_b": 0.7747332255348982,
     "difference": 0.142492381645848,
     "ci95": [
      0.062450094524905686,
      0.2225346687667903
     ],
     "relative": 0.18392444902239366,
     "wins_ties_losses": [
      2,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "mixed": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.7404505250933177,
     "mean_b": 0.6774090853766114,
     "difference": 0.06304143971670632,
     "ci95": [
      -0.07174591779077194,
      0.19450853038741853
     ],
     "relative": 0.09306258371432662,
     "wins_ties_losses": [
      5,
      0,
      3
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "multi_constraint": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.6043938612537156,
     "mean_b": 0.4593532453735542,
     "difference": 0.14504061588016148,
     "ci95": [
      -0.16571069784885145,
      0.4010876443072594
     ],
     "relative": 0.3157496269830681,
     "wins_ties_losses": [
      3,
      0,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "multilingual": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.5599626916264703,
     "mean_b": 0.7285144905884252,
     "difference": -0.168551798961955,
     "ci95": [
      -0.4234228388427291,
      -0.0007126192892729089
     ],
     "relative": -0.23136368753051811,
     "wins_ties_losses": [
      1,
      0,
      3
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "pair_de": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.4077212946450265,
     "mean_b": 0.43113200151788106,
     "difference": -0.02341070687285459,
     "ci95": [
      -0.09088267703326788,
      0.04501078517498322
     ],
     "relative": -0.054300554796287,
     "wins_ties_losses": [
      2,
      0,
      2
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "pair_en": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.4582838939535158,
     "mean_b": 0.4254877937941456,
     "difference": 0.03279610015937026,
     "ci95": [
      -0.03834011065922786,
      0.12923230985221595
     ],
     "relative": 0.07707882726064118,
     "wins_ties_losses": [
      2,
      0,
      2
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "paraphrase": {
     "units": 4,
     "left_out": 0,
     "mean_a": 0.7887198562968465,
     "mean_b": 0.6013307029695626,
     "difference": 0.1873891533272839,
     "ci95": [
      0.005949817441170124,
      0.3688284892133976
     ],
     "relative": 0.311624123634294,
     "wins_ties_losses": [
      3,
      0,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "remote": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.5145307058429031,
     "mean_b": 0.6027868683231492,
     "difference": -0.08825616248024612,
     "ci95": [
      -0.09582107384603011,
      -0.08069125111446213
     ],
     "relative": -0.1464135453477276,
     "wins_ties_losses": [
      0,
      0,
      2
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "salary": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.7870513889161442,
     "mean_b": 0.8193543138827798,
     "difference": -0.03230292496663556,
     "ci95": [
      -0.2670890820057774,
      0.2024832320725063
     ],
     "relative": -0.039424854936758104,
     "wins_ties_losses": [
      1,
      0,
      1
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "semantic": {
     "units": 10,
     "left_out": 0,
     "mean_a": 0.5808849669407568,
     "mean_b": 0.594372410185532,
     "difference": -0.013487443244775335,
     "ci95": [
      -0.11308366290759767,
      0.07298507996825161
     ],
     "relative": -0.02269190664581026,
     "wins_ties_losses": [
      5,
      0,
      5
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "seniority": {
     "units": 2,
     "left_out": 0,
     "mean_a": 0.5645937555056674,
     "mean_b": 0.792877028467643,
     "difference": -0.22828327296197556,
     "ci95": [
      -0.4382445931031073,
      -0.018321952820843812
     ],
     "relative": -0.2879176275331979,
     "wins_ties_losses": [
      0,
      0,
      2
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "skill": {
     "units": 3,
     "left_out": 0,
     "mean_a": 0.5929032242016371,
     "mean_b": 0.9337828614531695,
     "difference": -0.3408796372515323,
     "ci95": [
      -0.6454755191037653,
      -0.049402419724207114
     ],
     "relative": -0.3650523599469896,
     "wins_ties_losses": [
      0,
      0,
      3
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   }
  },
  "language": {
   "hybrid - vector": {
    "de": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.5943869221347465,
     "mean_b": 0.46362403694133286,
     "difference": 0.13076288519341372,
     "ci95": [
      0.01504060104483506,
      0.29661713379252724
     ],
     "relative": 0.2820450942451038,
     "wins_ties_losses": [
      5,
      2,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "en": {
     "units": 64,
     "left_out": 0,
     "mean_a": 0.7093960884859188,
     "mean_b": 0.6334103437373881,
     "difference": 0.07598574474853075,
     "ci95": [
      0.02638191917309993,
      0.12888519742883592
     ],
     "relative": 0.11996290477383556,
     "wins_ties_losses": [
      35,
      9,
      20
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "fr": {
     "units": 1,
     "left_out": 0,
     "mean_a": 0.627791906650984,
     "mean_b": 0.627791906650984,
     "difference": 0.0,
     "ci95": [
      0.0,
      0.0
     ],
     "relative": 0.0,
     "wins_ties_losses": [
      0,
      1,
      0
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "hybrid - fulltext": {
    "de": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.5943869221347465,
     "mean_b": 0.361228334786144,
     "difference": 0.23315858734860256,
     "ci95": [
      0.15568313564929653,
      0.3167112840106
     ],
     "relative": 0.6454604052216395,
     "wins_ties_losses": [
      8,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "en": {
     "units": 64,
     "left_out": 0,
     "mean_a": 0.7093960884859188,
     "mean_b": 0.5334311620712967,
     "difference": 0.17596492641462214,
     "ci95": [
      0.11897833963990145,
      0.23682350042357894
     ],
     "relative": 0.32987372865761305,
     "wins_ties_losses": [
      48,
      4,
      12
     ],
     "interval_excludes_zero": true,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "fr": {
     "units": 1,
     "left_out": 0,
     "mean_a": 0.627791906650984,
     "mean_b": 0.0,
     "difference": 0.627791906650984,
     "ci95": [
      0.627791906650984,
      0.627791906650984
     ],
     "relative": null,
     "wins_ties_losses": [
      1,
      0,
      0
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   },
   "hybrid_rerank - hybrid": {
    "de": {
     "units": 8,
     "left_out": 0,
     "mean_a": 0.5870136751988533,
     "mean_b": 0.5943869221347465,
     "difference": -0.007373246935893269,
     "ci95": [
      -0.06571953545865485,
      0.05544955296777947
     ],
     "relative": -0.01240479334473272,
     "wins_ties_losses": [
      4,
      0,
      4
     ],
     "interval_excludes_zero": false,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    },
    "en": {
     "units": 64,
     "left_out": 0,
     "mean_a": 0.6761078372746437,
     "mean_b": 0.7093960884859188,
     "difference": -0.033288251211275155,
     "ci95": [
      -0.10020139287112048,
      0.029276133570253247
     ],
     "relative": -0.04692477411642214,
     "wins_ties_losses": [
      29,
      3,
      32
     ],
     "interval_excludes_zero": false,
     "too_few_units": false,
     "seed": 0,
     "rounds": 10000
    },
    "fr": {
     "units": 1,
     "left_out": 0,
     "mean_a": 0.07311683844390995,
     "mean_b": 0.627791906650984,
     "difference": -0.5546750682070741,
     "ci95": [
      -0.5546750682070741,
      -0.5546750682070741
     ],
     "relative": -0.8835333210427023,
     "wins_ties_losses": [
      0,
      0,
      1
     ],
     "interval_excludes_zero": true,
     "too_few_units": true,
     "seed": 0,
     "rounds": 10000
    }
   }
  }
 },
 "latency_ms": {
  "fulltext": {
   "median": 8.820375000141212,
   "p95": 19.94366700091632,
   "calls": 240
  },
  "vector": {
   "median": 30.901000000085332,
   "p95": 54.99545800012129,
   "calls": 240
  },
  "hybrid": {
   "median": 37.472415999218356,
   "p95": 65.20149999960267,
   "calls": 240
  },
  "hybrid_rerank": {
   "median": 10369.214000000284,
   "p95": 11876.681375000771,
   "calls": 240
  },
  "hybrid_k10": {
   "median": 47.6384159992449,
   "p95": 141.0868329985533,
   "calls": 240
  },
  "hybrid_k30": {
   "median": 38.764749999245396,
   "p95": 79.93741699829116,
   "calls": 240
  },
  "hybrid_k100": {
   "median": 38.081291000708006,
   "p95": 72.79633300095156,
   "calls": 240
  },
  "hybrid_lexical_gate": {
   "median": 37.85329200036358,
   "p95": 66.66795800083491,
   "calls": 240
  }
 },
 "filters": [
  {
   "id": "q57",
   "text": "senior python backend engineer remote",
   "constraints": {
    "seniorities": [
     "senior"
    ],
    "remote_types": [
     "remote"
    ]
   },
   "parser_read": {
    "seniorities": true,
    "remote_types": true
   },
   "meets_without_filters": {
    "fulltext": 0.2,
    "vector": 0.3,
    "hybrid": 0.2,
    "hybrid_rerank": 0.4,
    "hybrid_k10": 0.2,
    "hybrid_k30": 0.2,
    "hybrid_k100": 0.2,
    "hybrid_lexical_gate": 0.2
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.2,
    "vector": 0.3,
    "hybrid": 0.2,
    "hybrid_rerank": 0.4,
    "hybrid_k10": 0.2,
    "hybrid_k30": 0.2,
    "hybrid_k100": 0.2,
    "hybrid_lexical_gate": 0.2
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q58",
   "text": "junior marketing role in Berlin",
   "constraints": {
    "seniorities": [
     "junior"
    ],
    "locations": [
     "Berlin"
    ]
   },
   "parser_read": {
    "seniorities": true,
    "locations": true
   },
   "meets_without_filters": {
    "fulltext": null,
    "vector": 0.1,
    "hybrid": 0.1,
    "hybrid_rerank": 0.2,
    "hybrid_k10": 0.1,
    "hybrid_k30": 0.1,
    "hybrid_k100": 0.1,
    "hybrid_lexical_gate": 0.1
   },
   "known_to_meet_without_filters": {
    "fulltext": null,
    "vector": 0.1,
    "hybrid": 0.1,
    "hybrid_rerank": 0.2,
    "hybrid_k10": 0.1,
    "hybrid_k30": 0.1,
    "hybrid_k100": 0.1,
    "hybrid_lexical_gate": 0.1
   },
   "hybrid_with_filters": {
    "results": 2,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q59",
   "text": "data scientist in Munich over 70k",
   "constraints": {
    "locations": [
     "Munich"
    ],
    "salary_floor": 70000
   },
   "parser_read": {
    "locations": true,
    "salary_floor": true
   },
   "meets_without_filters": {
    "fulltext": null,
    "vector": 0.0,
    "hybrid": 0.0,
    "hybrid_rerank": 0.2,
    "hybrid_k10": 0.0,
    "hybrid_k30": 0.0,
    "hybrid_k100": 0.0,
    "hybrid_lexical_gate": 0.0
   },
   "known_to_meet_without_filters": {
    "fulltext": null,
    "vector": 0.0,
    "hybrid": 0.0,
    "hybrid_rerank": 0.0,
    "hybrid_k10": 0.0,
    "hybrid_k30": 0.0,
    "hybrid_k100": 0.0,
    "hybrid_lexical_gate": 0.0
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 0.0
   }
  },
  {
   "id": "q60",
   "text": "remote product manager",
   "constraints": {
    "remote_types": [
     "remote"
    ]
   },
   "parser_read": {
    "remote_types": true
   },
   "meets_without_filters": {
    "fulltext": 0.5,
    "vector": 0.2,
    "hybrid": 0.4,
    "hybrid_rerank": 1.0,
    "hybrid_k10": 0.4,
    "hybrid_k30": 0.4,
    "hybrid_k100": 0.4,
    "hybrid_lexical_gate": 0.4
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.5,
    "vector": 0.2,
    "hybrid": 0.4,
    "hybrid_rerank": 1.0,
    "hybrid_k10": 0.4,
    "hybrid_k30": 0.4,
    "hybrid_k100": 0.4,
    "hybrid_lexical_gate": 0.4
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q61",
   "text": "software engineer Zurich",
   "constraints": {
    "locations": [
     "Zurich"
    ]
   },
   "parser_read": {
    "locations": true
   },
   "meets_without_filters": {
    "fulltext": 0.6,
    "vector": 0.8,
    "hybrid": 0.7,
    "hybrid_rerank": 0.7,
    "hybrid_k10": 0.9,
    "hybrid_k30": 0.7,
    "hybrid_k100": 0.7,
    "hybrid_lexical_gate": 0.7
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.6,
    "vector": 0.8,
    "hybrid": 0.7,
    "hybrid_rerank": 0.7,
    "hybrid_k10": 0.9,
    "hybrid_k30": 0.7,
    "hybrid_k100": 0.7,
    "hybrid_lexical_gate": 0.7
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q62",
   "text": "account executive London",
   "constraints": {
    "locations": [
     "London"
    ]
   },
   "parser_read": {
    "locations": true
   },
   "meets_without_filters": {
    "fulltext": 0.5,
    "vector": 0.7,
    "hybrid": 0.7,
    "hybrid_rerank": 0.7,
    "hybrid_k10": 0.6,
    "hybrid_k30": 0.7,
    "hybrid_k100": 0.7,
    "hybrid_lexical_gate": 0.6
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.5,
    "vector": 0.7,
    "hybrid": 0.7,
    "hybrid_rerank": 0.7,
    "hybrid_k10": 0.6,
    "hybrid_k30": 0.7,
    "hybrid_k100": 0.7,
    "hybrid_lexical_gate": 0.6
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q63",
   "text": "engineer salary over 100k",
   "constraints": {
    "salary_floor": 100000
   },
   "parser_read": {
    "salary_floor": true
   },
   "meets_without_filters": {
    "fulltext": 1.0,
    "vector": 1.0,
    "hybrid": 1.0,
    "hybrid_rerank": 0.9,
    "hybrid_k10": 1.0,
    "hybrid_k30": 1.0,
    "hybrid_k100": 1.0,
    "hybrid_lexical_gate": 1.0
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.25,
    "vector": 0.1,
    "hybrid": 0.1,
    "hybrid_rerank": 0.1,
    "hybrid_k10": 0.1,
    "hybrid_k30": 0.1,
    "hybrid_k100": 0.1,
    "hybrid_lexical_gate": 0.25
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 0.1
   }
  },
  {
   "id": "q64",
   "text": "marketing manager 60000 EUR",
   "constraints": {
    "salary_floor": 60000
   },
   "parser_read": {
    "salary_floor": true
   },
   "meets_without_filters": {
    "fulltext": null,
    "vector": 1.0,
    "hybrid": 1.0,
    "hybrid_rerank": 1.0,
    "hybrid_k10": 1.0,
    "hybrid_k30": 1.0,
    "hybrid_k100": 1.0,
    "hybrid_lexical_gate": 1.0
   },
   "known_to_meet_without_filters": {
    "fulltext": null,
    "vector": 0.1,
    "hybrid": 0.1,
    "hybrid_rerank": 0.0,
    "hybrid_k10": 0.1,
    "hybrid_k30": 0.1,
    "hybrid_k100": 0.1,
    "hybrid_lexical_gate": 0.1
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 0.1
   }
  },
  {
   "id": "q65",
   "text": "head of sales",
   "constraints": {
    "seniorities": [
     "lead",
     "principal"
    ]
   },
   "parser_read": {
    "seniorities": false
   },
   "meets_without_filters": {
    "fulltext": 0.4,
    "vector": 0.1,
    "hybrid": 0.5,
    "hybrid_rerank": 0.5,
    "hybrid_k10": 0.4,
    "hybrid_k30": 0.4,
    "hybrid_k100": 0.5,
    "hybrid_lexical_gate": 0.4
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.4,
    "vector": 0.1,
    "hybrid": 0.5,
    "hybrid_rerank": 0.5,
    "hybrid_k10": 0.4,
    "hybrid_k30": 0.4,
    "hybrid_k100": 0.5,
    "hybrid_lexical_gate": 0.4
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q66",
   "text": "entry level data analyst",
   "constraints": {
    "seniorities": [
     "junior",
     "intern"
    ]
   },
   "parser_read": {
    "seniorities": false
   },
   "meets_without_filters": {
    "fulltext": null,
    "vector": 0.1,
    "hybrid": 0.1,
    "hybrid_rerank": 0.1,
    "hybrid_k10": 0.1,
    "hybrid_k30": 0.1,
    "hybrid_k100": 0.1,
    "hybrid_lexical_gate": 0.1
   },
   "known_to_meet_without_filters": {
    "fulltext": null,
    "vector": 0.1,
    "hybrid": 0.1,
    "hybrid_rerank": 0.1,
    "hybrid_k10": 0.1,
    "hybrid_k30": 0.1,
    "hybrid_k100": 0.1,
    "hybrid_lexical_gate": 0.1
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q67",
   "text": "fully remote customer support",
   "constraints": {
    "remote_types": [
     "remote"
    ]
   },
   "parser_read": {
    "remote_types": true
   },
   "meets_without_filters": {
    "fulltext": 0.7,
    "vector": 0.5,
    "hybrid": 0.6,
    "hybrid_rerank": 0.6,
    "hybrid_k10": 0.8,
    "hybrid_k30": 0.6,
    "hybrid_k100": 0.6,
    "hybrid_lexical_gate": 0.6
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.7,
    "vector": 0.5,
    "hybrid": 0.6,
    "hybrid_rerank": 0.6,
    "hybrid_k10": 0.8,
    "hybrid_k30": 0.6,
    "hybrid_k100": 0.6,
    "hybrid_lexical_gate": 0.6
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  },
  {
   "id": "q68",
   "text": "remote devops engineer",
   "constraints": {
    "remote_types": [
     "remote"
    ]
   },
   "parser_read": {
    "remote_types": true
   },
   "meets_without_filters": {
    "fulltext": 0.3,
    "vector": 0.3,
    "hybrid": 0.4,
    "hybrid_rerank": 0.4,
    "hybrid_k10": 0.4,
    "hybrid_k30": 0.4,
    "hybrid_k100": 0.4,
    "hybrid_lexical_gate": 0.4
   },
   "known_to_meet_without_filters": {
    "fulltext": 0.3,
    "vector": 0.3,
    "hybrid": 0.4,
    "hybrid_rerank": 0.4,
    "hybrid_k10": 0.4,
    "hybrid_k30": 0.4,
    "hybrid_k100": 0.4,
    "hybrid_lexical_gate": 0.4
   },
   "hybrid_with_filters": {
    "results": 10,
    "known_to_meet": 1.0
   }
  }
 ]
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

- search_benchmark_queries: no labels (inputs only). q01-q44 copied unchanged from search_queries; q45-q80 written by Claude on 2026-12-22 before any system ran on them
- search_labels: AI-generated labels. graded 0/1/2 by an AI assistant (Claude) on 2026-12-20 from title and company; pooled top-10 of fulltext, vector, hybrid and reranked search; pool shuffled, system hidden
- search_labels_7b_ai: AI-generated labels. blind pooled grading by Claude on 2026-12-22 (evals/judging.py), from excerpts of the description

## Limitations

- search_benchmark_queries: written by the same assistant that grades them
- search_benchmark_queries: 36 final queries: intervals are wide
- search_labels: not reviewed by a human
- search_labels: pooled: results outside the pool count as 0
- search_labels: graded from titles, not full text
- search_labels_7b_ai: not reviewed by a human
- search_labels_7b_ai: excerpts, not always the full description
- search_labels_7b_ai: pooled to depth 10: jobs no method found count as not relevant
- queries without any relevant judged job are excluded from the means, not scored 0
- pooled to depth 10 over the eight methods compared; a job no method found is assumed not relevant
- the final queries were written and graded by the same assistant

Latency (ms): {'fulltext': {'median': 8.820375000141212, 'p95': 19.94366700091632, 'calls': 240}, 'vector': {'median': 30.901000000085332, 'p95': 54.99545800012129, 'calls': 240}, 'hybrid': {'median': 37.472415999218356, 'p95': 65.20149999960267, 'calls': 240}, 'hybrid_rerank': {'median': 10369.214000000284, 'p95': 11876.681375000771, 'calls': 240}, 'hybrid_k10': {'median': 47.6384159992449, 'p95': 141.0868329985533, 'calls': 240}, 'hybrid_k30': {'median': 38.764749999245396, 'p95': 79.93741699829116, 'calls': 240}, 'hybrid_k100': {'median': 38.081291000708006, 'p95': 72.79633300095156, 'calls': 240}, 'hybrid_lexical_gate': {'median': 37.85329200036358, 'p95': 66.66795800083491, 'calls': 240}}
