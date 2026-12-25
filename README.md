# Zippto Night Owl Analysis

Analysis of Zippto's midnight-to-4 AM delivery launch (India AI Open Round 2).

## What this script does
- Cleans raw `orders.csv` data (removes 1,133 duplicate rows, removes test orders, standardizes city names, converts 102,224 UTC timestamps to IST, separates negative refund rows).
- Computes unit economics and contribution margin per order for Night vs. Day.
- Answers all 12 business questions and evaluates the free-delivery experiment.

## Key Finding
- Night orders lose **-₹20.99/order** (vs **+₹97.19/order** for day), driven by fixed night store costs and lower AOV.
- **Recommendation:** Do not scale night delivery unconditionally at current unit economics.
