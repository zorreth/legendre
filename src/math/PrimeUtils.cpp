#include "PrimeUtils.h"

#include <boost/multiprecision/cpp_int.hpp>
#include <boost/multiprecision/miller_rabin.hpp>
#include <boost/random/mersenne_twister.hpp>
#include <boost/random/uniform_int_distribution.hpp>

using boost::multiprecision::cpp_int;

boost::random::mt19937 rng;

bool isPrime(const cpp_int &n) {
  if (n < 2)
    return false;

  return boost::multiprecision::miller_rabin_test(n, 25, rng);
}

cpp_int nextPrime(cpp_int n) {
  if (n < 2)
    return 2;

  if (++n == 2)
    return n;

  if (n % 2 == 0)
    ++n;

  while (!isPrime(n))
    n += 2;

  return n;
}

cpp_int previousPrime(cpp_int n) {
  if (n <= 2)
    return 2;

  if (--n == 2)
    return n;

  if (n % 2 == 0)
    --n;

  while (n >= 3 && !isPrime(n))
    n -= 2;

  return n >= 3 ? n : cpp_int(2);
}

cpp_int randomNumber(unsigned bits) {
  cpp_int result = 0;

  boost::random::uniform_int_distribution<unsigned> dist(0, 1);

  for (unsigned i = 0; i < bits; ++i) {
    if (dist(rng))
      result |= cpp_int(1) << i;
  }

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
