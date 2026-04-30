const mongoose = require("mongoose");

const saleSchema = new mongoose.Schema({
  store: Number,
  date: Date,
  weeklySales: Number,
  holidayFlag: Boolean,
  temperature: Number,
  fuelPrice: Number,
  cpi: Number,
  unemployment: Number
});

module.exports = mongoose.model("Sale", saleSchema);