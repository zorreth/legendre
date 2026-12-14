#pragma once

#include <boost/multiprecision/cpp_int.hpp>

using boost::multiprecision::cpp_int;

bool isPrime(const cpp_int &n);
cpp_int nextPrime(cpp_int n);
cpp_int previousPrime(cpp_int n);
cpp_int randomPrime(unsigned bits);
