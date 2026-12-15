# -*- coding: utf-8 -*-
"""
Created on Fri Jun  2 10:19:21 2023

Min_Gate_Opening_Check


@author: g2encjer
"""

import pandas as pd

one_spwy_gate = {
    'Elev': [1543, 1544, 1545, 1546, 1547, 1548, 1549, 1550, 1551, 1552, 1553, 1554, 1555, 1556, 1557, 1558, 1559, 1560, 1561, 1562, 1563, 1564, 1565, 1566, 1567, 1568, 1569, 1570, 1571, 1572, 1573, 1574],
    '1G_Min': [90, 100, 220, 240, 260, 270, 290, 300, 480, 500, 520, 540, 550, 570, 790, 810, 830, 850, 870, 1120, 1140, 1170, 1190, 1220, 1240, 1520, 1540, 1570, 1600, 1620, 1920, 3940],
    '1G_Max': [390, 720, 1080, 1390, 1730, 2100, 2500, 2800, 3240, 3710, 4200, 4720, 5260, 5820, 6400, 7010, 7630, 8280, 8950, 9630, 10340, 11070, 11820, 12590, 13380, 14210, 14550, 15400, 16280, 16620, 18030, 18380],
    'Free Flow': [390, 720, 1110, 1550, 2040, 2570, 3140, 3740, 4380, 5060, 5760, 6500, 7260, 8050, 8870, 9710, 10580, 11480, 12400, 13340, 14300, 15290, 16300, 17330, 18370, 19450, 20540, 21650, 22770, 23920, 25090, 26270]
}

SPWY_Rating = pd.DataFrame(one_spwy_gate)

SPWY_Rating['2G_Min'] = SPWY_Rating['1G_Min'] * 2
SPWY_Rating['3G_Min'] = SPWY_Rating['1G_Min'] * 3
SPWY_Rating['4G_Min'] = SPWY_Rating['1G_Min'] * 4
SPWY_Rating['5G_Min'] = SPWY_Rating['1G_Min'] * 5
SPWY_Rating['6G_Min'] = SPWY_Rating['1G_Min'] * 6

SPWY_Rating['2G_Max'] = SPWY_Rating['1G_Max'] * 2
SPWY_Rating['3G_Max'] = SPWY_Rating['1G_Max'] * 3
SPWY_Rating['4G_Max'] = SPWY_Rating['1G_Max'] * 4
SPWY_Rating['5G_Max'] = SPWY_Rating['1G_Max'] * 5
SPWY_Rating['6G_Max'] = SPWY_Rating['1G_Max'] * 6


# Define the column headers for the new table
Min_Flow = [1000, 1200, 1500]


# Create an empty list to store the rows of the new table
rows = []

# Iterate over each elevation in the 'Elev' column
for index in SPWY_Rating.index:
    # Create an empty list to store the cells of the current row
    row = []
    
    # Iterate over each column header
    for min_flow in Min_Flow:
        # Check the conditions and assign the value accordingly
        if SPWY_Rating.loc[SPWY_Rating.index == index, '1G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '1G_Max'].values[0]:
            row.append(1)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '2G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '2G_Max'].values[0]:
            row.append(2)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '3G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '3G_Max'].values[0]:
            row.append(3)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '4G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '4G_Max'].values[0]:
            row.append(4)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '5G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '5G_Max'].values[0]:
            row.append(5)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '6G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '6G_Max'].values[0]:
            row.append(6)
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

SPWY_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
SPWY_Gates_Used['Elev'] = SPWY_Rating['Elev']



one_RO_gate = {
    'Elev': [1420,1422,1424,1426,1428,1430,1432,1434,1436,1438,1440,1442,1444,1446,1448,1450,1452,1454,1456,1458,1460,1462,1464,1466,1468,1470,1472,1474,1476,1478,1480,1482,1484,1486,1488,1490,1492,1494,1496,1498,1500,1502,1504,1506,1508,1510,1512,1514,1516,1518,1520,1522,1524,1526,1528,1530,1532,1534,1536,1538,1540,1542,1544,1546,1548,1550
],
    '1G_Min': [470,472,475,479,483,486,489,493,496,500,504,507,510,513,516,519,522,525,528,531,534,538,542,546,550,554,557,560,563,566,569,572,575,578,581,584,587,590,593,596,599,602,605,608,611,614,617,620,623,626,629,632,635,638,641,644,647,651,654,657,660,663,666,669,672,675
],
    '1G_Max': [2616,2650,2684,2719,2753,2788,2822,2857,2891,2926,2960,2992,3024,3057,3089,3121,3153,3185,3218,3250,3282,3313,3344,3376,3407,3438,3469,3500,3532,3563,3594,3625,3657,3688,3720,3751,3782,3814,3845,3877,3908,3934,3960,3986,4012,4038,4063,4089,4115,4141,4167,4196,4226,4255,4284,4314,4343,4372,4401,4431,4460,4486,4513,4539,4566,4592
],
    'Free Flow': [3380,3428,3476,3524,3572,3620,3668,3716,3764,3812,3864,3916,3964,4013,4062,4110,4159,4208,4257,4305,4354,4403,4451,4500,4547,4594,4641,4688,4736,4783,4830,4875,4920,4965,5010,5055,5100,5145,5190,5235,5280,5324,5368,5412,5456,5500,5540,5580,5620,5660,5700,5738,5776,5814,5852,5890,5920,5950,5980,6010,6040,6070,6100,6130,6160,6190
]
}

RO_Rating = pd.DataFrame(one_RO_gate)

RO_Rating['2G_Min'] = RO_Rating['1G_Min'] * 2
RO_Rating['2G_Max'] = RO_Rating['1G_Max'] * 2



# Define the column headers for the new table
Min_Flow = [1000, 1200, 1500]


# Create an empty list to store the rows of the new table
rows = []

# Iterate over each elevation in the 'Elev' column
for index in RO_Rating.index:
    # Create an empty list to store the cells of the current row
    row = []
    
    # Iterate over each column header
    for min_flow in Min_Flow:
        # Check the conditions and assign the value accordingly
        if RO_Rating.loc[RO_Rating.index == index, '1G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '1G_Max'].values[0]:
            row.append(1)
        elif RO_Rating.loc[RO_Rating.index == index, '2G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '2G_Max'].values[0]:
            row.append(2)
        elif RO_Rating.loc[RO_Rating.index == index, '3G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '3G_Max'].values[0]:
            row.append(3)
        elif RO_Rating.loc[RO_Rating.index == index, '4G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '4G_Max'].values[0]:
            row.append(4)
        elif RO_Rating.loc[RO_Rating.index == index, '5G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '5G_Max'].values[0]:
            row.append(5)
        elif RO_Rating.loc[RO_Rating.index == index, '6G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '6G_Max'].values[0]:
            row.append(6)
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

RO_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
RO_Gates_Used['Elev'] = RO_Rating['Elev']
