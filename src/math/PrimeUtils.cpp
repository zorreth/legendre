#include "PrimeUtils.h"
#include "RandomUtils.h"

#include <boost/multiprecision/cpp_int.hpp>
#include <boost/multiprecision/miller_rabin.hpp>

using boost::multiprecision::cpp_int;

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
