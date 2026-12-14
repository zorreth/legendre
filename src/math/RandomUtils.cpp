#include "RandomUtils.h"
#include "PrimeUtils.h"

#include <boost/multiprecision/cpp_int.hpp>
#include <boost/random/mersenne_twister.hpp>
#include <boost/random/uniform_int_distribution.hpp>

using boost::multiprecision::cpp_int;

boost::random::mt19937 rng;

cpp_int randomBits(unsigned bits) {
  cpp_int result = 0;

  boost::random::uniform_int_distribution<unsigned> dist(0, 1);

  for (unsigned i = 0; i < bits; ++i) {
    if (dist(rng))
      result |= cpp_int(1) << i;
  }

  return result;
}

cpp_int randomNumber(unsigned bits) {
  if (bits == 0)
    throw std::invalid_argument("Invalid bit length");

  cpp_int result = randomBits(bits);
  result |= cpp_int(1) << (bits - 1);

  return result;
}

cpp_int randomPrime(unsigned bits) {
  while (true) {
    cpp_int candidate = randomNumber(bits);

    candidate |= 1;

    if (isPrime(candidate))
      return candidate;
  }
}

cpp_int randomBetween(const cpp_int &a, const cpp_int &b) {
  if (a > b)
    throw std::invalid_argument("Invalid range");

  cpp_int range = b - a + 1;

  if (range == 1)
    return a;

  unsigned bits = boost::multiprecision::msb(range - 1) + 1;

  while (true) {
    cpp_int n = randomBits(bits);

    if (n < range)
      return a + n;
  }
}
