#pragma once

#include <boost/multiprecision/cpp_int.hpp>
#include <boost/random/mersenne_twister.hpp>

using boost::multiprecision::cpp_int;

extern boost::random::mt19937 rng;

cpp_int randomPrime(unsigned bits);
cpp_int randomBetween(const cpp_int &a, const cpp_int &b);
